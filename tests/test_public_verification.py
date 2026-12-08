from contextlib import closing
from copy import deepcopy
from datetime import date, timedelta
import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts.export_public_sqlite import populate
from scripts.verify_release import compare_programme_text, verify, verify_day, verify_interview_seconds, source_entries
from slantindex.archive import connect
from slantindex.demo import demo_pack
from slantindex.editorial import import_pack
from slantindex.release import ROOT, build, json_value
from slantindex.reviewed_contributions import current_assessments, reviewed_window
from slantindex.schedule import source_url
from slantindex.schedule_evidence import write_evidence
from slantindex.text_batches import text_batches


LAST = date(2026, 11, 27)
FIXTURE = Path(__file__).with_name("fixtures") / "2026-11-22.json"


def edition(mode, pack=None, end=LAST):
    with closing(connect(":memory:")) as db:
        if pack:
            import_pack(db, pack)
        result = build(db, end, mode, ROOT / "data/archive")
        return json.loads(json.dumps(result, default=json_value))


class PublicVerificationTests(unittest.TestCase):
    def test_july_replay_distinguishes_edition_source_from_council_score_evidence(self):
        data = edition("observed", end=date(2026, 7, 31))
        bundle = data["textReviews"]
        row, = [row for row in bundle["decisions"] if row["person"] == "Tomáš Kašparovský"
                and row["date"] == "2026-06-18" and row["axis"] == "cultural"]
        episode = next(ep for ep in data["broadcasts"] if ep["source"] == row["recording"])
        review = bundle["assessments"][row["assessment"]]
        self.assertEqual(row["source"], episode["creditSource"])
        self.assertTrue(review["evidence"]["url"].startswith("https://radavs.cz/"))
        self.assertNotEqual(review["evidence"]["url"], row["source"])
        self.assertEqual((row["revision"], row["status"], row["slots"]), (2, "relevant", []))
        self.assertEqual((review["subject"], review["score"]), ("rada-vysokych-skol", 0))
        self.assertEqual(sum(slot["repeat"] for slot in episode["slots"]), 3)
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        row["source"] = review["evidence"]["url"]
        with self.assertRaisesRegex(ValueError, "text review source"):
            verify(data)

    def test_august_replay_keeps_distinct_scope_evidence_and_unscored_relevance(self):
        data = edition("observed", end=date(2026, 8, 31))
        bundle = data["textReviews"]
        episode = next(ep for ep in data["broadcasts"] if ep.get("creditSource", "").endswith("-9637454"))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21200119, False), (21200226, True), (21200258, True), (21200277, True)])
        rows = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row["source"] == episode["creditSource"] and not row["slots"] for row in rows))
        economic, = [row for row in rows if (row["person"], row["axis"]) == ("Dušan Uhlík", "economic")]
        self.assertEqual((economic["revision"], economic["status"], economic["assessment"]), (2, "relevant", None))
        self.assertTrue(economic["scopeSource"].endswith("_2608221852_elev"))
        history, = economic["corrections"]
        self.assertEqual((history["fromStatus"], history["toStatus"], history["source"]),
                         ("excluded", "relevant", economic["scopeSource"]))
        self.assertTrue(all(row["organization"] is None for row in rows if row["capacity"] == "independent"))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            saved, = db.execute("SELECT document FROM reviewed_appearance WHERE recording = ? AND person = ? AND axis = ?",
                                (episode["source"], "Dušan Uhlík", "economic")).fetchone()
            self.assertEqual(json.loads(saved), economic)

    @classmethod
    def setUpClass(cls):
        cls.observed = edition("observed")
        cls.demo = edition("demo", demo_pack(LAST))

    def test_text_reviews_are_downloadable_without_granting_a_weight(self):
        data = edition("observed", end=date(2026, 12, 4))
        self.assertIsNone(data["researchWindow"])
        self.assertEqual(data["airtime"], [])
        bundle = data["textReviews"]
        decision = next(item for item in bundle["decisions"]
                        if item["person"] == "Jiří Ludvík" and item["axis"] == "cultural")
        self.assertEqual(decision["slots"], [])
        self.assertNotIn("premiereSlot", decision)
        review = bundle["assessments"][decision["assessment"]]
        self.assertEqual((review["subject"], review["organization"], review["score"]),
                         ("hudebni-festival-znojmo", "Hudební festival Znojmo", 1))
        check_result = verify(data)
        self.assertEqual(check_result["textReviews"]["decisions"], len(bundle["decisions"]))
        self.assertEqual(check_result["axes"], {"economic": None, "cultural": None})
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            saved, = db.execute("SELECT document FROM reviewed_appearance WHERE person = ? AND axis = ?",
                                ("Jiří Ludvík", "cultural")).fetchone()
            self.assertEqual(json.loads(saved), decision)
        decision["slots"].append(1)
        with self.assertRaisesRegex(ValueError, "unweighted text review slots"):
            verify(data)

    def test_interview_without_a_programme_slot_is_exported_as_text_evidence(self):
        data = edition("observed", end=date(2026, 12, 4))
        bundle = data["textReviews"]
        interviews = {item["date"]: item for item in bundle["unmatchedEditions"] if item["show"] == "Ranní Plus"}
        interview = interviews["2026-12-04"]
        komarek = interviews["2026-12-02"]
        self.assertEqual([item["id"] for item in interview["programmeCandidates"]], [21440966])
        self.assertEqual([item["id"] for item in komarek["programmeCandidates"]], [21440736, 21440741, 21440746])
        recording_sources = {item["source"] for item in data["broadcasts"]}
        for day, person, slots, status, organization, assessments in (
            ("2026-11-30", "Ivana Anderlová", [21384235], ("relevant", "relevant"), None, (None, None)),
            ("2026-12-01", "Zdeněk Beránek", [21440617, 21440623, 21440633], ("excluded", "relevant"),
             "Velvyslanectví České republiky v Tallinnu", (None, "velvyslanectvi-cr-v-tallinnu-cultural-2026-12")),
            ("2026-12-03", "Martin Ehl", [21440853], ("relevant", "excluded"), None, (None, None)),
        ):
            entry = interviews[day]
            self.assertNotIn(entry["source"], recording_sources)
            self.assertEqual([item["id"] for item in entry["programmeCandidates"]], slots)
            self.assertEqual({(item["person"], item["axis"], item["status"], item["organization"],
                               item["assessment"], tuple(item["slots"]))
                              for item in bundle["decisions"] if item["recording"] == entry["source"]},
                             {(person, axis, state, organization, assessment, ())
                              for axis, state, assessment in zip(("economic", "cultural"), status, assessments)})
        self.assertEqual({(item["person"], item["axis"], item["status"], item["assessment"], tuple(item["slots"]))
                          for item in bundle["decisions"] if item["recording"] == komarek["source"]},
                         {("Luboš Komárek", "economic", "relevant", None, ()),
                          ("Luboš Komárek", "cultural", "excluded", None, ())})
        recording = interview["source"]
        self.assertNotIn(recording, {item["source"] for item in data["broadcasts"]})
        decisions = [item for item in bundle["decisions"] if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"], tuple(item["slots"]))
                          for item in decisions},
                         {("Zdeněk Zajíček", "economic", "excluded", ()),
                          ("Zdeněk Zajíček", "cultural", "relevant", ())})
        cultural = next(item for item in decisions if item["axis"] == "cultural")
        review = bundle["assessments"][cultural["assessment"]]
        self.assertEqual((review["organization"], review["score"], review["status"], review["revision"]),
                         ("Hospodářská komora ČR", None, "insufficient", 2))
        correction, = review["corrections"]
        self.assertEqual((correction["from"]["score"], correction["to"]["score"]), (1, None))
        self.assertTrue(correction["source"].startswith("https://ipc.gov.cz/"))
        self.assertTrue(all(item["scopeSource"] == item["source"] and item["revision"] == 2 for item in decisions))
        moderators = data["programmePresenters"]["2026-12-04"]
        self.assertCountEqual([(item["slotId"], item["name"]) for item in moderators],
                              [(slot_id, name) for slot_id in (21440955, 21440958, 21440961, 21440966, 21440971)
                               for name in ("Martina Mašková", "Martin Matějka")])
        self.assertEqual(verify(data)["textReviews"]["unmatchedEditions"], len(bundle["unmatchedEditions"]))
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            self.assertEqual(db.execute("SELECT matched_recording FROM reviewed_edition WHERE source = ?",
                                        (recording,)).fetchone(), (None,))
            self.assertIsNone(db.execute("SELECT source FROM recording WHERE source = ?", (recording,)).fetchone())
            self.assertEqual(db.execute("SELECT count(*) FROM reviewed_appearance WHERE recording = ?",
                                        (recording,)).fetchone(), (2,))
            self.assertEqual(db.execute("SELECT slot FROM reviewed_programme_candidate WHERE recording = ?",
                                        (recording,)).fetchall(), [(21440966,)])
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        invalid = deepcopy(data)
        invalid_edition = next(item for item in invalid["textReviews"]["unmatchedEditions"] if item["source"] == recording)
        invalid_edition["programmeCandidates"][0]["id"] = 1
        with self.assertRaisesRegex(ValueError, "Invalid programme candidates"):
            verify(invalid)
        interview["slots"] = [{"id": 21440966}]
        with self.assertRaisesRegex(ValueError, "Invalid unmatched text review edition"):
            verify(data)

    def test_roman_ceska_keeps_both_candidates_out_of_the_weighted_release(self):
        data = edition("observed", end=date(2026, 12, 7))
        reviews = data["textReviews"]
        interview, = (row for row in reviews["unmatchedEditions"]
                      if row["creditSource"].endswith("-9661500"))
        self.assertEqual([row["id"] for row in interview["programmeCandidates"]], [21441256, 21441261])
        self.assertNotIn(interview["source"], {row["source"] for row in data["broadcasts"]})
        decisions = [row for row in reviews["decisions"] if row["recording"] == interview["source"]]
        self.assertEqual(
            {(row["person"], row["axis"], row["status"]) for row in decisions},
            {("Roman Češka", "economic", "relevant"), ("Roman Češka", "cultural", "excluded")},
        )
        self.assertTrue(all(not row["slots"] and row["assessment"] is None
                            and row["organization"] is None for row in decisions))
        replay = {"broadcasts": [], "textReviews": {"unmatchedEditions": [interview]}}
        response = {"data": [{"id": row["id"], "description": row["quote"]}
                             for row in interview["programmeCandidates"]]}
        compare_programme_text(replay, "2026-12-07", response)
        response["data"][1]["description"] = "Ranní Plus. Politika, společnost, byznys, věda."
        with self.assertRaisesRegex(ValueError, "21441261 programme candidate quotation changed"):
            compare_programme_text(replay, "2026-12-07", response)
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_budget_debates_link_scores_to_their_owners_without_weighting(self):
        data = edition("observed", end=date(2026, 12, 4))
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row["date"] == "2026-11-30"
                and row["source"].endswith(("-9660090", "-9659899"))]
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(not row["slots"] and "premiereSlot" not in row for row in rows))
        economic = [
            (row["person"], bundle["assessments"][row["assessment"]])
            for row in rows if row["axis"] == "economic"
        ]
        self.assertEqual({(person, assessment["subject"], assessment["score"])
                          for person, assessment in economic},
                         {("Klára Dostálová", "ano", -1), ("Ondřej Krutílek", "ods", -1),
                          ("Věra Kovářová", "stan", 1), ("Vojtěch Munzar", "ods", -1),
                          ("Jana Murová", "jana-murova", 1)})
        self.assertEqual({row["person"] for row in rows if row["status"] == "excluded"},
                         {"Klára Dostálová", "Ondřej Krutílek"})
        self.assertEqual({row["person"] for row in rows if row["status"] == "awaiting"},
                         {"Věra Kovářová", "Vojtěch Munzar", "Jana Murová"})
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_evening_news_keeps_distinct_guest_topics_unweighted(self):
        data = edition("observed", end=date(2026, 12, 4))
        episode = next(row for row in data["broadcasts"] if row.get("creditSource", "").endswith("-9659620"))
        self.assertEqual(episode["listedGuestCount"], 3)
        self.assertEqual([slot["id"] for slot in episode["slots"]], [21383997])
        rows = [row for row in data["textReviews"]["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(not row["slots"] and row["assessment"] is None for row in rows))
        self.assertEqual({(row["person"], row["axis"]) for row in rows if row["status"] == "relevant"},
                         {("Tomáš Holub", "economic"), ("Jan Růžička", "cultural")})
        holub = next(row for row in rows if row["person"] == "Tomáš Holub" and row["axis"] == "economic")
        self.assertEqual((holub["capacity"], holub["organization"]), ("expert", None))
        self.assertEqual(holub["scopeSource"], "https://centrumverejnychfinanci.cz/jsme_videt_a_slyset/")
        self.assertEqual(sum(row["status"] == "excluded" for row in rows), 4)

    def test_text_repeat_candidate_keeps_the_two_schedule_slots_and_one_contribution(self):
        day = "2026-12-05"
        data = edition("observed", end=date.fromisoformat(day))
        episode = next(item for item in data["broadcasts"] if item["source"].endswith("-9660955"))
        morning, evening = episode["slots"]
        self.assertEqual((morning["id"], evening["id"], evening["repeatCandidateOf"]),
                         (21441085, 21441129, 21441085))
        self.assertFalse(morning["repeat"] or evening["repeat"])
        decisions = [row for row in data["textReviews"]["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual({(row["person"], row["axis"], row["status"]) for row in decisions},
                         {("Petra Hřebíčková", axis, "excluded") for axis in ("economic", "cultural")})
        self.assertTrue(all(not row["slots"] and row["assessment"] is None for row in decisions))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        response = {"data": [{"id": slot["id"], "description": slot["programmeQuote"] + " Anotace vydání."}
                             for slot in episode["slots"]]}
        candidate_release = {"broadcasts": [episode]}
        compare_programme_text(candidate_release, day, response)
        response["data"][1]["description"] += " Jiné vysílání."
        with self.assertRaisesRegex(ValueError, "matching annotation"):
            compare_programme_text(candidate_release, day, response)
        evening["repeatCandidateOf"] = evening["id"]
        with self.assertRaisesRegex(ValueError, "Invalid repeat candidate"):
            verify(data)

    def test_documented_repeats_keep_attributions_on_the_original_edition(self):
        data = edition("observed", end=date(2026, 12, 5))
        episodes = {row["creditSource"].rsplit("-", 1)[-1]: row for row in data["broadcasts"]
                    if row.get("creditSource")}
        for source, slots, people, organization in (
            ("9660905", [21441037, 21441053], {"Kateřina Chauveau"}, "Bwindi Orphans"),
            ("9661087", [21441083, 21441127], {"Viktor Žárský", "Vojtěch Kotecký"}, None),
        ):
            with self.subTest(source=source):
                episode = episodes[source]
                self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                                 list(zip(slots, [False, True])))
                self.assertEqual(episode["listedGuestCount"], len(people))
                self.assertEqual(episode["organizations"], [organization] if organization else [])
                decisions = [row for row in data["textReviews"]["decisions"]
                             if row["recording"] == episode["source"]]
                self.assertCountEqual([(row["person"], row["axis"]) for row in decisions],
                                      [(person, axis) for person in people for axis in ("economic", "cultural")])
                self.assertTrue(all(row["status"] == "excluded" and row["assessment"] is None
                                    and row["organization"] == organization and not row["slots"]
                                    for row in decisions))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_december_seventh_reuses_credits_only_for_documented_editions(self):
        day = "2026-12-07"
        data = edition("observed", end=date.fromisoformat(day))
        by_slot = {slot["id"]: (episode, slot) for episode in data["broadcasts"] for slot in episode["slots"]}
        for repeated, original, total_guests in (
            (21441233, 21441100, 1),
            (21441239, 21441175, 1),
            (21441241, 21441083, 2),
            (21441245, 21441087, None),
        ):
            with self.subTest(repeated=repeated):
                episode, repeat = by_slot[repeated]
                self.assertIs(episode, by_slot[original][0])
                self.assertTrue(repeat["repeat"])
                self.assertEqual(episode.get("listedGuestCount"), total_guests)

        science, scheduled = by_slot[21441293]
        self.assertFalse(scheduled["repeat"])
        self.assertNotIn("listedGuestCount", science)
        self.assertEqual(science["organizations"], [])
        credits = data["programmePresenters"][day]
        morning = (21441250, 21441253, 21441256, 21441261, 21441266)
        expected = [(slot_id, name) for name in ("Daniela Vrbová", "Tomáš Pavlíček") for slot_id in morning]
        expected.extend((slot_id, "Lenka Vahalová") for slot_id in (21441296, 21441302, 21441308))
        self.assertCountEqual([(item["slotId"], item["name"]) for item in credits], expected)
        self.assertTrue(all(item["slotId"] not in by_slot for item in credits))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_expired_pirate_budget_proposal_is_public_without_applying_to_later_appearances(self):
        review_id = "pirati-economic-2026-10-prvni-cteni"
        during = edition("observed", end=date(2026, 10, 22))["textReviews"]
        review = during["assessments"][review_id]
        self.assertEqual((review["subject"], review["organization"], review["axis"], review["score"]),
                         ("pirati", "Piráti", "economic", 1))
        self.assertEqual((review["since"], review["until"]), ("2026-10-20", "2026-10-23"))

        later = edition("observed", end=date(2026, 10, 27))
        reviewed = later["textReviews"]
        self.assertNotIn(review_id, reviewed["assessments"])
        self.assertEqual(reviewed["historicalAssessments"][review_id], review)
        interview = next(ep for ep in later["broadcasts"] if ep.get("creditSource", "").endswith("-9652761"))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in interview["slots"]], [(21321991, False)])
        self.assertEqual(set(interview["organizations"]), {"Piráti", "ANO"})
        decisions = [row for row in reviewed["decisions"] if row["recording"] == interview["source"]]
        self.assertEqual(
            {(row["person"], row["axis"], row["status"], row["assessment"], tuple(row["slots"]))
             for row in decisions},
            {("Ivan Bartoš", "economic", "relevant", None, ()),
             ("Ivan Bartoš", "cultural", "excluded", None, ()),
             ("Roman Kubíček", "economic", "relevant", "ano-economic-2025", ()),
             ("Roman Kubíček", "cultural", "excluded", None, ())},
        )
        self.assertEqual(verify(later)["axes"], {"economic": None, "cultural": None})
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, later)
            saved, = db.execute("SELECT document FROM historical_assessment WHERE id = ?", (review_id,)).fetchone()
            self.assertEqual(json.loads(saved), review)

        current = edition("observed", end=date(2026, 12, 7))
        self.assertIsNone(current["textReviews"]["assessments"]["pirati-economic-2026-11"]["score"])
        current["textReviews"]["historicalAssessments"][review_id]["subject"] = "ivan-bartos"
        with self.assertRaisesRegex(ValueError, "must have expired and belong to a public institution"):
            verify(current)

    def test_prachy_uses_an_unscored_personal_review_and_edition_specific_exclusions(self):
        data = edition("observed", end=date(2026, 12, 5))
        bundle = data["textReviews"]
        review_id = "pavel-hnat-economic-insufficient-2026-11"
        review = bundle["assessments"][review_id]
        self.assertEqual((review["subject"], review["organization"], review["score"], review["status"]),
                         ("pavel-hnat", None, None, "insufficient"))
        self.assertEqual(review["since"], "2026-11-28")
        for day, slot_id in (("2026-11-28", 21384080), ("2026-12-05", 21441106)):
            with self.subTest(day=day):
                episode = next(ep for ep in data["broadcasts"] if any(slot["id"] == slot_id for slot in ep["slots"]))
                self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(slot_id, False)])
                self.assertEqual((episode["date"], episode["listedGuestCount"], episode["organizations"]), (day, 1, []))
                claims = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
                self.assertCountEqual([(row["axis"], row["status"], row["assessment"]) for row in claims],
                                      [("economic", "relevant", review_id), ("cultural", "excluded", None)])
                self.assertTrue(all(row["source"] == episode["creditSource"] and row["organization"] is None
                                    and row["person"] == "Pavel Hnát" and not row["slots"] for row in claims))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_school_choice_assessment_and_labour_law_participation_keep_distinct_owners(self):
        data = edition("observed", end=date(2026, 12, 5))
        bundle = data["textReviews"]
        paq_id = "paq-research-cultural-2026-09-24"
        paq = bundle["assessments"][paq_id]
        self.assertEqual((paq["subject"], paq["organization"], paq["axis"], paq["score"], paq["since"]),
                         ("paq-research", "PAQ Research", "cultural", 1, "2026-09-24"))
        self.assertFalse(any(row.get("assessment") == paq_id for row in bundle["decisions"]))
        episode = next(ep for ep in data["broadcasts"] if ep.get("creditSource", "").endswith("-9658331"))
        self.assertEqual((episode["listedGuestCount"], episode["organizations"]), (1, []))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383619, False), (21383669, True), (21384127, True), (21384172, True)])
        decisions = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        self.assertCountEqual(
            [(d["person"], d["axis"], d["status"], d["assessment"], d["organization"], d["slots"]) for d in decisions],
            [("Petr Bezouška", axis, "relevant", None, None, []) for axis in ("economic", "cultural")])
        lobbio = next(row for row in bundle["decisions"] if row["person"] == "Věnek Bonuš" and row["axis"] == "economic")
        self.assertEqual((lobbio["revision"], lobbio["assessment"]), (2, "lobbio-economic-insufficient-2026-04"))
        correction, = lobbio["corrections"]
        self.assertEqual((correction["fromAssessment"], correction["toAssessment"]), (None, lobbio["assessment"]))
        review = bundle["assessments"][lobbio["assessment"]]
        self.assertEqual((review["subject"], review["status"], review["score"]), ("lobbio", "insufficient", None))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_public_relevance_correction_can_be_traced_to_its_source(self):
        data = edition("observed", end=date(2026, 12, 5))
        decision, = [row for row in data["textReviews"]["decisions"]
                     if row["person"] == "Jan Sobotka" and row["axis"] == "economic"]
        history, = decision["corrections"]
        self.assertEqual((decision["status"], decision["assessment"], decision["slots"]), ("relevant", None, []))
        self.assertEqual((history["fromStatus"], history["toStatus"], history["source"]),
                         ("awaiting", "relevant", decision["source"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            saved, = db.execute("SELECT document FROM reviewed_appearance WHERE person = ? AND axis = ?",
                                ("Jan Sobotka", "economic")).fetchone()
            self.assertEqual(json.loads(saved)["corrections"], [history])
        history["toStatus"] = "excluded"
        with self.assertRaisesRegex(ValueError, "latest contribution correction"):
            verify(data)

    def test_alarm_assessment_history_is_public_but_only_current_scores_are_applicable(self):
        data = edition("observed", end=date(2026, 12, 5))
        assessments = data["textReviews"]["assessments"]
        keys = [f"alarm-{axis}-2026-11" for axis in ("economic", "cultural")]
        for key in keys:
            review = assessments[key]
            changes = review["corrections"]
            self.assertEqual([(c["from"]["score"], c["to"]["score"]) for c in changes], [(None, 1), (1, 2)])
            self.assertEqual((review["revision"], review["score"], review["subject"]), (3, 2, "alarm"))
            self.assertEqual(changes[0]["to"], changes[1]["from"])
            self.assertEqual(changes[1]["to"]["since"], review["since"])
            self.assertFalse(any(row.get("assessment") == key for row in data["textReviews"]["decisions"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            saved, = db.execute("SELECT document FROM public_assessment WHERE id = ?", (keys[0],)).fetchone()
            self.assertEqual(json.loads(saved), assessments[keys[0]])
        assessments[keys[0]]["corrections"][-1]["to"]["score"] = 0
        with self.assertRaisesRegex(ValueError, "latest assessment correction"):
            verify(data)

    def test_public_nrr_correction_links_both_appearances_without_transferring_personal_scores(self):
        key = "narodni-rozpoctova-rada-economic-2026"
        for day, person, slots in (
            (date(2026, 9, 27), "Mojmír Hampl", [21258686, 21258735, 21258924, 21258951]),
            (date(2026, 12, 5), "Petr Musil", [21440764]),
        ):
            with self.subTest(person=person):
                data = edition("observed", end=day)
                bundle = data["textReviews"]
                review = bundle["assessments"][key]
                self.assertEqual((review["subject"], review["status"], review["score"]),
                                 ("narodni-rozpoctova-rada", "insufficient", None))
                decision, = [row for row in bundle["decisions"] if row["person"] == person and row.get("assessment") == key]
                self.assertEqual((decision["status"], decision["revision"], decision["slots"]), ("relevant", 2, []))
                self.assertEqual(decision["capacity"], "institution")
                self.assertEqual(decision["organization"], review["organization"])
                episode = next(ep for ep in data["broadcasts"] if ep["source"] == decision["recording"])
                self.assertEqual([slot["id"] for slot in episode["slots"]], slots)
                self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_september_labour_debate_keeps_affiliation_out_of_scores_and_only_excludes_evidenced_axis(self):
        data = edition("observed", end=date(2026, 9, 27))
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row["recording"].endswith("/mela-se-snizit-podpora-v-nezamestnanosti")]
        self.assertCountEqual(
            [(row["person"], row["axis"], row["status"], row.get("assessment")) for row in rows],
            [("Martin Pánek", "economic", "relevant", "martin-panek-economic-2026"),
             ("Martin Pánek", "cultural", "relevant", None),
             ("Daniel Hůle", "economic", "relevant", "daniel-hule-economic-2026"),
             ("Daniel Hůle", "cultural", "excluded", None)],
        )
        self.assertTrue(all(row["organization"] is None and not row["slots"] for row in rows))
        for key, subject, score in (("martin-panek-economic-2026", "martin-panek", -1),
                                    ("daniel-hule-economic-2026", "daniel-hule", None)):
            review = bundle["assessments"][key]
            self.assertEqual((review["subject"], review["organization"], review["score"]), (subject, None, score))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_radiokniha_uses_broadcast_day_for_editions_published_after_midnight(self):
        data = edition("observed", end=date(2026, 12, 5))
        episodes = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        for day, slot_id, archive_id, title in (
            ("2026-12-04", 21441042, "3709328", "Co je psáno, to je dáno"),
            ("2026-12-05", 21441133, "3710177", "Fantom ulice"),
        ):
            with self.subTest(day=day):
                episode = episodes[slot_id]
                slot, = episode["slots"]
                self.assertEqual((episode["date"], episode["show"], episode["listedGuestCount"]),
                                 (day, "Radiokniha", 0))
                self.assertTrue(episode["source"].endswith("-" + archive_id))
                self.assertEqual((slot["start"], slot["repeat"], slot["programmeQuote"]),
                                 (day + "T23:33:00+01:00", False, title))
        recordings = {episodes[slot_id]["source"] for slot_id in (21440816, 21440929, 21441042, 21441133)}
        self.assertEqual(len(recordings), 4)
        self.assertFalse(any(row["recording"] in recordings for row in data["textReviews"]["decisions"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_december_fifth_reprises_share_one_edition_and_its_reviews(self):
        data = edition("observed", end=date(2026, 12, 5))
        episodes = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        for earlier, repeat, guests, expected_statuses in (
            (21441018, 21441045, {"Jan Sobotka"}, ("relevant", "awaiting")),
            (21440977, 21441046, {"Ondřej Stratilík"}, ("relevant", "excluded")),
            (21440980, 21441051, {"Eva Hladíková", "Lubomír Hladík"}, ("excluded", "excluded")),
            (21440986, 21441068, {"Irena Kalhousová"}, ("excluded", "awaiting")),
            (21440699, 21441112, {"Martha Issová"}, ("excluded", "relevant")),
        ):
            with self.subTest(repeat=repeat):
                original = episodes[earlier]
                self.assertIs(episodes[repeat], original)
                first, *_, replay = original["slots"]
                self.assertEqual((first["id"], replay["id"], replay["repeat"]), (earlier, repeat, True))
                self.assertTrue(first["programmeQuote"])
                self.assertEqual(replay["programmeQuote"], first["programmeQuote"])
                self.assertEqual(original["listedGuestCount"], len(guests))
                decisions = [row for row in data["textReviews"]["decisions"]
                             if row["recording"] == original["source"]]
                self.assertCountEqual(
                    [(row["person"], row["axis"], row["status"]) for row in decisions],
                    [(person, axis, status) for person in guests for axis, status in
                     zip(("economic", "cultural"), expected_statuses, strict=True)])
                self.assertTrue(all(not row["slots"] and "premiereSlot" not in row for row in decisions))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_film_incentives_review_belongs_to_the_producers_association(self):
        data = edition("observed", end=date(2026, 12, 5))
        episode = next(item for item in data["broadcasts"] if item.get("creditSource", "").endswith("-9661242"))
        self.assertEqual(episode["listedGuestCount"], 3)
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(21441092, False)])
        self.assertNotIn("Ministerstvo kultury", episode["organizations"])
        bundle = data["textReviews"]
        decisions = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual(len(decisions), 6)
        self.assertEqual(sum(row["status"] == "excluded" for row in decisions), 3)
        self.assertTrue(all(not row["slots"] for row in decisions))
        claim = next(row for row in decisions if row["person"] == "Vratislav Šlajer" and row["axis"] == "economic")
        assessment = bundle["assessments"][claim["assessment"]]
        self.assertEqual((claim["organization"], assessment["subject"], assessment["score"], assessment["status"]),
                         ("Asociace producentů v audiovizi", "asociace-producentu-v-audiovizi", None, "insufficient"))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
        claim["organization"] = "Státní fond audiovize"
        with self.assertRaisesRegex(ValueError, "organization does not match"):
            verify(data)

    def test_producers_association_financing_topic_is_outside_cultural_axis(self):
        data = edition("observed", end=date(2026, 12, 7))
        episode = next(row for row in data["broadcasts"] if row.get("creditSource", "").endswith("-9661558"))
        bundle = data["textReviews"]
        review_id = "asociace-producentu-v-audiovizi-cultural-insufficient-2026"
        review = bundle["assessments"][review_id]
        self.assertEqual((review["subject"], review["axis"], review["status"], review["score"]),
                         ("asociace-producentu-v-audiovizi", "cultural", "insufficient", None))
        self.assertEqual(review["since"], "2026-10-23")
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(21441284, False)])
        cultural = next(row for row in bundle["decisions"] if row["recording"] == episode["source"]
                        and row["person"] == "Vratislav Šlajer" and row["axis"] == "cultural")
        self.assertEqual((cultural["status"], cultural["assessment"], cultural["slots"]), ("excluded", None, []))
        self.assertEqual(cultural["revision"], 2)
        self.assertEqual(cultural["corrections"][-1]["fromStatus"], "awaiting")
        self.assertEqual(cultural["corrections"][-1]["toStatus"], "excluded")
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_kratom_review_replaces_party_fallback_with_documented_personal_score(self):
        data = edition("observed", end=date(2026, 12, 7))
        episode = next(row for row in data["broadcasts"] if row.get("creditSource", "").endswith("-9661670"))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(21441318, False)])
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(not row["slots"] for row in rows))
        self.assertTrue(all(row["status"] == "awaiting" for row in rows if row["axis"] == "economic"))
        claim = next(row for row in rows if row["subject"] == "boris-stastny" and row["axis"] == "cultural")
        self.assertEqual((claim["status"], claim["organization"], claim["revision"]), ("relevant", "Motoristé sobě", 2))
        position = bundle["assessments"][claim["assessment"]]
        self.assertEqual((position["subject"], position["organization"], position["since"], position["score"]),
                         ("boris-stastny", None, "2026-12-01", -1))
        correction, = claim["corrections"]
        self.assertEqual(correction["fromAssessment"], "motoriste-sobe-cultural-2025")
        self.assertEqual(correction["toAssessment"], claim["assessment"])
        self.assertEqual(correction["source"], position["evidence"]["url"])
        self.assertNotEqual(correction["source"], claim["source"])
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_trojan_profile_keeps_workplace_and_unscored_positions_out_of_broadcast_credit(self):
        data = edition("observed", end=date(2026, 12, 7))
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row.get("subject") == "vaclav-trojan"]
        self.assertCountEqual([(row["axis"], row["organization"], row["assessment"]) for row in rows],
                              [("economic", "ANO", None), ("cultural", "ANO", "ano-cultural-2025")])
        profiles = current_assessments([review for batch in text_batches(ROOT / "data/research")
                                        for review in batch.get("assessments", ())
                                        if review["subject"] == "vaclav-trojan"])
        for axis in ("economic", "cultural"):
            key = f"vaclav-trojan-{axis}-insufficient-2026-12"
            self.assertNotIn(key, bundle["assessments"])
            review = profiles[key]
            self.assertEqual((review["subject"], review["organization"], review["status"], review["score"]),
                             ("vaclav-trojan", None, "insufficient", None))
        for axis, score, revision in (("economic", -1, 3), ("cultural", 1, 2)):
            review = bundle["assessments"][f"ano-{axis}-2025"]
            self.assertEqual((review["subject"], review["score"], review["revision"]), ("ano", score, revision))
            self.assertEqual(review["corrections"][-1]["from"]["score"], score)
        episode = next(row for row in data["broadcasts"] if row.get("creditSource", "").endswith("-9661670"))
        self.assertNotIn("Fakultní nemocnice u sv. Anny v Brně", episode["organizations"])
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_tax_debate_keeps_the_paq_score_separate_from_bhs_professional_affiliation(self):
        data = edition("observed", end=date(2026, 12, 7))
        episode = next(row for row in data["broadcasts"] if row.get("creditSource", "").endswith("-9661478"))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21441269, False), (21441334, True)])
        self.assertEqual(episode["organizations"], ["PAQ Research"])
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        paq_id = "paq-research-economic-2025"
        self.assertCountEqual([(row["person"], row["axis"], row["status"], row["assessment"]) for row in rows],
                              [("Petr Vilím", "economic", "relevant", paq_id),
                               ("Petr Vilím", "cultural", "excluded", None),
                               ("Štěpán Křeček", "economic", "relevant", None),
                               ("Štěpán Křeček", "cultural", "excluded", None)])
        self.assertTrue(all(not row["slots"] for row in rows))
        paq = bundle["assessments"][paq_id]
        self.assertEqual((paq["subject"], paq["score"], paq["since"], paq["revision"]),
                         ("paq-research", 1, "2025-09-11", 2))
        correction, = paq["corrections"]
        self.assertEqual(correction["source"], "https://www.paqresearch.cz/post/kapital-majetek/")
        self.assertNotEqual(correction["source"], paq["evidence"]["url"])
        for axis in ("economic", "cultural"):
            key = f"bh-securities-{axis}-insufficient-2026-12"
            bhs = bundle["assessments"][key]
            self.assertEqual((bhs["subject"], bhs["axis"], bhs["status"], bhs["score"]),
                             ("bh-securities", axis, "insufficient", None))
            self.assertFalse(any(row.get("assessment") == key for row in bundle["decisions"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_noon_news_keeps_institutional_profile_scores_outside_excluded_contributions(self):
        data = edition("observed", end=date(2026, 12, 4))
        episode = next(item for item in data["broadcasts"] if item.get("creditSource", "").endswith("-9659531"))
        self.assertEqual(episode["listedGuestCount"], 3)
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(21383963, False)])
        bundle = data["textReviews"]
        rows = [row for row in bundle["decisions"] if row["recording"] == episode["source"]]
        self.assertEqual({(row["person"], row["axis"]) for row in rows if row["status"] == "relevant"},
                         {("Leo Steiner", "economic"), ("Filip Křenek", "economic")})
        self.assertEqual(sum(row["status"] == "excluded" for row in rows), 4)
        self.assertTrue(all(not row["slots"] and row["assessment"] is None and row["organization"] is None
                            for row in rows))
        review_id = "dtest-cultural-2026-07"
        review = bundle["assessments"][review_id]
        self.assertEqual((review["subject"], review["organization"], review["axis"], review["score"]),
                         ("dtest", "dTest", "cultural", 1))
        self.assertTrue(all(row.get("assessment") != review_id for row in bundle["decisions"]))
        result = verify(data)
        self.assertEqual(result["axes"], {"economic": None, "cultural": None})
        self.assertEqual(result["textReviews"]["assessments"], len(bundle["assessments"]))
        for change in ({"subject": "jan-sura"}, {"until": "2026-12-04"}, {"since": "2026-12-05"}):
            with self.subTest(change=change):
                bundle["assessments"][review_id] = review | change
                with self.assertRaisesRegex(ValueError, "current public institution"):
                    verify(data)

    def test_shared_news_editions_publish_distinct_guests_and_apply_institutional_scores(self):
        data = edition("observed", end=date(2026, 12, 4))
        by_slot = {
            21440651: {"Věnek Bonuš", "Radek Motzke", "Vendula Kazlauskas"},
            21440685: {"Jakub Eberle", "Jan Romportl", "Pavel Šturma"},
            21440764: {"Petr Musil", "Jiří Horecký", "Iva Čermák Přivřelová"},
            21440798: {"Ondřej Leinert", "Ondřej Jonáš", "Michal Smetana"},
            21440876: {"Mikuláš Minář", "Patrik Nacher", "Vilém Žák"},
            21440910: {"Jana Boudníková Ďurišová", "Martin Smrčka", "Martin Mejstřík"},
            21440989: {"Štěpán Kochánek", "Lukáš Jelínek", "Dalibor Roháč"},
            21441023: {"Magda Faltová", "Libor Juha", "Pavel Ryjáček"},
        }
        editions = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]
                    if slot["id"] in by_slot}
        bundle = data["textReviews"]
        for slot, people in by_slot.items():
            episode = editions[slot]
            self.assertEqual(episode["listedGuestCount"], 3)
            decisions = [d for d in bundle["decisions"] if d["recording"] == episode["source"]]
            self.assertEqual({(d["person"], d["axis"]) for d in decisions},
                             {(person, axis) for person in people for axis in ("economic", "cultural")})
            self.assertTrue(all(not d["slots"] and "premiereSlot" not in d for d in decisions))
        lobbio = bundle["assessments"]["lobbio-cultural-2026-09-23"]
        self.assertEqual((lobbio["subject"], lobbio["organization"], lobbio["score"]),
                         ("lobbio", "Lobbio", 1))
        applications = [d for d in bundle["decisions"] if d.get("assessment") == lobbio["id"]]
        self.assertEqual([(d["recording"], d["person"], d["capacity"]) for d in applications],
                         [(editions[21440651]["source"], "Věnek Bonuš", "institution")])
        business = next(e for e in data["broadcasts"] if any(s["id"] == 21440645 for s in e["slots"]))
        self.assertEqual([(s["id"], s["repeat"]) for s in business["slots"]],
                         [(21440645, False), (21440695, True)])
        self.assertNotIn("listedGuestCount", business)
        musil = {d["axis"]: d for d in bundle["decisions"] if d["person"] == "Petr Musil"
                 and d["recording"] == editions[21440764]["source"]}
        self.assertEqual((musil["economic"]["status"], musil["economic"]["organization"]),
                         ("relevant", "Národní rozpočtová rada"))
        nrr = bundle["assessments"][musil["economic"]["assessment"]]
        self.assertEqual((nrr["subject"], nrr["status"], nrr["score"]),
                         ("narodni-rozpoctova-rada", "insufficient", None))
        self.assertEqual(musil["cultural"]["status"], "excluded")
        review_id = "sdruzeni-pro-integraci-a-migraci-cultural-2025"
        review = bundle["assessments"][review_id]
        self.assertEqual((review["subject"], review["organization"], review["axis"], review["score"]),
                         ("sdruzeni-pro-integraci-a-migraci", "Sdružení pro integraci a migraci", "cultural", 1))
        applications = [d for d in bundle["decisions"] if d.get("assessment") == review_id]
        self.assertEqual({(d["person"], d["date"], d["capacity"]) for d in applications}, {
            ("Magda Faltová", "2026-11-30", "institution"), ("Magda Faltová", "2026-12-04", "institution")})
        poledni = editions[21440876]["source"]
        decisions = {d["person"]: d for d in bundle["decisions"]
                     if d["recording"] == poledni and d["axis"] == "cultural"}
        self.assertEqual(decisions["Mikuláš Minář"]["assessment"], "milion-chvilek-cultural-2026")
        self.assertEqual(decisions["Patrik Nacher"]["status"], "relevant")
        ano = bundle["assessments"]["ano-cultural-2025"]
        self.assertEqual((ano["subject"], ano["organization"], ano["axis"], ano["score"]),
                         ("ano", "ANO", "cultural", 1))
        self.assertEqual(decisions["Patrik Nacher"]["assessment"], "ano-cultural-2025")
        applications = [d for d in bundle["decisions"] if d.get("assessment") == ano["id"]]
        self.assertEqual({(d["person"], d["date"], d["revision"]) for d in applications},
                         {("Patrik Nacher", "2026-11-27", 1), ("Patrik Nacher", "2026-12-03", 2)})
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_december_night_repeats_keep_edition_credits_and_unweighted_axis_reviews(self):
        data = edition("observed", end=date(2026, 12, 4))
        expected = {
            21440693: (21440720, "Zdeněk Vojtíšek", "institution", "Dingir"),
            21440699: (21440716, "Martha Issová", "independent", None),
        }
        broadcasts = {slot["id"]: episode for episode in data["broadcasts"] for slot in episode["slots"]}
        bundle = data["textReviews"]
        for premiere, (repeat, guest, capacity, organization) in expected.items():
            episode = broadcasts[premiere]
            self.assertEqual(episode["date"], "2026-12-01")
            self.assertEqual(episode["listedGuestCount"], 1)
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                             [(premiere, False), (repeat, True)])
            appearance = [r for r in bundle["decisions"] if r["recording"] == episode["source"]]
            self.assertEqual({(r["person"], r["capacity"], r["organization"]) for r in appearance},
                             {(guest, capacity, organization)})
            self.assertEqual({(r["axis"], r["status"]) for r in appearance},
                             {("economic", "excluded"), ("cultural", "relevant")})
            self.assertTrue(all(not r["slots"] for r in appearance))
            assessments = {r["axis"]: r["assessment"] for r in appearance}
            self.assertIsNone(assessments["economic"])
            if organization is None:
                self.assertIsNone(assessments["cultural"])
            else:
                review = bundle["assessments"][assessments["cultural"]]
                self.assertEqual((review["subject"], review["status"], review["score"]),
                                 ("dingir", "insufficient", None))
        report = broadcasts[21440806]
        self.assertNotIn("listedGuestCount", report)
        self.assertFalse(any(r["recording"] == report["source"] for r in bundle["decisions"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_tema_plus_keeps_library_affiliation_distinct_from_relevance(self):
        data = edition("observed", end=date(2026, 12, 5))
        episode = next(ep for ep in data["broadcasts"] if ep["source"].endswith("-9661175"))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [(21441123, False)])
        self.assertEqual(episode["listedGuestCount"], 3)
        organization, = episode["organizations"]
        self.assertEqual(organization, "1. prezidentská knihovna")
        bundle = data["textReviews"]
        review = bundle["assessments"]["1-prezidentska-knihovna-cultural-insufficient-2026-09"]
        self.assertEqual((review["subject"], review["organization"], review["score"], review["status"]),
                         ("1-prezidentska-knihovna", organization, None, "insufficient"))
        rows = [r for r in bundle["decisions"] if r["recording"] == episode["source"]]
        self.assertCountEqual(
            [r["person"] for r in rows],
            ["Alžběta Kutilová", "Nina Rutová", "Pavla Semeráková"] * 2,
        )
        self.assertEqual(sum(r["status"] == "excluded" for r in rows), 5)
        pending, = [r for r in rows if r["status"] != "excluded"]
        self.assertEqual((pending["person"], pending["axis"], pending["status"], pending["organization"]),
                         ("Pavla Semeráková", "cultural", "awaiting", organization))
        self.assertTrue(all(not r["slots"] and r["assessment"] is None for r in rows))
        self.assertTrue(all(r["capacity"] == "expert" and r["organization"] is None
                            for r in rows if r["person"] == "Nina Rutová"))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_december_fifth_archive_repeats_use_earlier_edition_evidence(self):
        data = edition("observed", end=date(2026, 12, 5))
        episodes = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        for earlier, repeat in (
            (21440995, 21441049), (21441031, 21441057), (21440974, 21441059),
            (21441035, 21441065), (21440806, 21441081), (21384300, 21441102),
            (21440693, 21441108), (21440693, 21441125),
        ):
            with self.subTest(repeat=repeat):
                episode = episodes[earlier]
                self.assertIs(episodes[repeat], episode)
                source = next(slot for slot in episode["slots"] if slot["id"] == earlier)
                aired = next(slot for slot in episode["slots"] if slot["id"] == repeat)
                self.assertTrue(aired["repeat"])
                self.assertTrue(source["programmeQuote"])
                self.assertEqual(aired["programmeQuote"], source["programmeQuote"])
        bundle = data["textReviews"]
        ex_libris = episodes[21440693]
        claims = [row for row in bundle["decisions"] if row["recording"] == ex_libris["source"]]
        self.assertCountEqual([(row["axis"], row["status"], row["assessment"]) for row in claims],
                              [("economic", "excluded", None),
                               ("cultural", "relevant", "dingir-cultural-2026-12-01")])
        self.assertTrue(all(row["organization"] == "Dingir" and row["person"] == "Zdeněk Vojtíšek"
                            and row["date"] == "2026-12-01" and not row["slots"] for row in claims))
        for repeat in (21441057, 21441081):
            self.assertNotIn("listedGuestCount", episodes[repeat])
            self.assertFalse(any(row["recording"] == episodes[repeat]["source"] for row in bundle["decisions"]))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

    def test_matched_documentary_repeats_keep_text_decisions_without_guest_weight(self):
        data = edition("observed", end=date(2026, 12, 4))
        parts = sorted((ep for ep in data["broadcasts"] if "tomana-broda" in ep["source"]),
                       key=lambda ep: ep["date"])
        self.assertEqual([[slot["id"] for slot in ep["slots"]] for ep in parts],
                         [[21384009, 21384039], [21441035]])
        self.assertTrue(all(slot["repeat"] for ep in parts for slot in ep["slots"]))
        for data, bundle, expected in ((data, data["textReviews"], 4),
                                       (self.observed, self.observed["researchWindow"], 2)):
            recording_ids = {ep["source"] for ep in parts}
            decisions = [d for d in bundle["decisions"] if d["recording"] in recording_ids]
            self.assertEqual(len(decisions), expected)
            for decision in decisions:
                self.assertEqual((decision["status"], decision["assessment"], decision["slots"]),
                                 ("excluded", None, []))
                self.assertNotIn("premiereSlot", decision)
            verify(data)

    def test_institution_decision_replays_from_published_guest_credits(self):
        data = deepcopy(self.observed)
        axes = data["views"]["prehled"]["filters"]["externi"]["summary"]["axes"]
        # The November 2 health debate already has a four-guest programme credit.
        debate_weight = 50 * 60
        # Martina Bulánková represents Ministr zdraví in the November 12 interview.
        school_meals_weight = (24 + 26) * 60
        self.assertEqual(axes["economic"]["time"]["bins"]["1"], 299.5 * 60 + school_meals_weight)
        self.assertEqual(axes["economic"]["time"]["bins"]["-1"], 442 * 60 + debate_weight)
        self.assertEqual(axes["economic"]["time"]["bins"]["-2"], 39 * 60)
        self.assertEqual(axes["economic"]["time"]["bins"]["2"], 13.5 * 60)
        self.assertEqual(data["researchWindow"]["approved"]["economic"]["scoredMinutes"],
                         794 + (debate_weight + school_meals_weight) / 60)
        self.assertEqual(data["researchWindow"]["approved"]["economic"]["scoredGuests"], 23)
        # The audited fixture already contains the November 27 premiere and same-day repeat.
        nacher_weight = (26 + 27) * 60
        self.assertEqual(axes["cultural"]["time"]["bins"]["1"], 282.5 * 60 + nacher_weight)
        self.assertEqual(axes["cultural"]["time"]["bins"]["-1"], 154 * 60)
        # Pavel Barša receives one third of the credited 53-minute programme term.
        barsa_weight = 53 * 60 / 3
        self.assertEqual(axes["cultural"]["time"]["bins"]["2"], 39 * 60 + barsa_weight)
        self.assertEqual(axes["cultural"]["time"]["bins"]["-2"], 50 * 60)
        self.assertEqual(data["researchWindow"]["approved"]["cultural"]["scoredMinutes"],
                         525.5 + (nacher_weight + barsa_weight) / 60)
        self.assertEqual(data["researchWindow"]["approved"]["cultural"]["scoredGuests"], 12)
        # Two scored guests in the refinery debate count separately. Adding its repeats
        # to their airtime does not create another original appearance for either guest.
        self.assertEqual(data["researchWindow"]["approved"]["economic"]["firstAppearances"], 22)
        self.assertEqual(data["researchWindow"]["approved"]["cultural"]["firstAppearances"], 11)
        self.assertEqual(axes["economic"]["time"]["reasons"], ["coverage"])
        self.assertEqual(axes["cultural"]["time"]["reasons"], ["coverage"])
        refinery = [d for d in data["researchWindow"]["decisions"] if d["person"] in ("Jan Hrnčíř", "Jan Jakob")
                    and d["axis"] == "economic"]
        self.assertEqual(len(refinery), 2)
        self.assertTrue(all(d["premiereSlot"] == 21383202 and len(d["slots"]) > 1 for d in refinery))
        debate = [d for d in data["researchWindow"]["decisions"] if 21381308 in d["slots"]]
        self.assertEqual(len(debate), 8)
        self.assertTrue(all(d["premiereSlot"] == 21381308 and d["slots"] == [21381308]
                            and (d["creditMethod"], d["participantCount"]) == ("equal-share", 4) for d in debate))
        self.assertEqual({d["person"]: d["assessment"] for d in debate if d["axis"] == "economic"}, {
            "Jiří Mašek": "ano-economic-2025",
            "Zdenka Němečková Crkvenjaš": "ods-economic-2026",
            "Václav Pláteník": "kdu-csl-economic-2025",
            "Jan Síla": "spd-economic-2025",
        })
        self.assertTrue(all(d["status"] == "awaiting" and d["assessment"] is None
                            for d in debate if d["axis"] == "cultural"))
        kdu = data["researchWindow"]["assessments"]["kdu-csl-economic-2025"]
        self.assertEqual((kdu["status"], kdu["score"]), ("scored", -1))
        ods = next(d for d in data["researchWindow"]["decisions"] if d["person"] == "Renáta Zajíčková")
        self.assertEqual((ods["creditMethod"], ods["participantCount"]), ("equal-share", 2))
        # Add the existing programme weights of the three PTK debate terms on both axes.
        vesely = [d for d in data["researchWindow"]["decisions"] if d["person"] == "Karel Veselý"]
        self.assertEqual({(d["axis"], d["status"], tuple(d["slots"])) for d in vesely}, {
            ("economic", "excluded", (21383613, 21383663, 21383683)),
            ("cultural", "excluded", (21383613, 21383663, 21383683)),
        })
        # The November 2 history episode and its two repeats already have audited weights.
        stehlik = [d for d in data["researchWindow"]["decisions"] if d["person"] == "Michal Stehlík"]
        self.assertEqual({(d["axis"], d["status"], tuple(d["slots"])) for d in stehlik}, {
            ("economic", "excluded", (21381316, 21419658, 21381838)),
            ("cultural", "excluded", (21381316, 21419658, 21381838)),
        })
        # The existing archived credits cover Fantová's original interview and two repeats.
        fantova = [d for d in data["researchWindow"]["decisions"] if d["person"] == "Simona Fantová"]
        self.assertEqual({(d["axis"], d["status"], tuple(d["slots"])) for d in fantova}, {
            ("economic", "excluded", (21382980, 21383030, 21383048)),
            ("cultural", "excluded", (21382980, 21383030, 21383048)),
        })
        edition_weight = (20 + 25 + 24 + 25 + 25 + 27 + 20 + 25 + 24) * 60
        gaza_edition_weight = 53 * 60
        self.assertEqual(axes["cultural"]["time"]["excluded"],
                         1070.5 * 60 + edition_weight + school_meals_weight)
        self.assertEqual(axes["economic"]["time"]["excluded"],
                         718 * 60 + edition_weight + gaza_edition_weight)
        self.assertAlmostEqual(data["researchWindow"]["approved"]["economic"]["coverage"],
                               (794 * 60 + debate_weight + school_meals_weight)
                               / (721364 - edition_weight - gaza_edition_weight))
        self.assertAlmostEqual(data["researchWindow"]["approved"]["cultural"]["coverage"],
                               (525.5 * 60 + nacher_weight + barsa_weight)
                               / (700214 - edition_weight - school_meals_weight))
        self.assertAlmostEqual(data["researchWindow"]["approved"]["economic"]["missingMinutes"],
                               6419.64 - (0.6 * edition_weight + debate_weight + school_meals_weight
                                          + 0.6 * gaza_edition_weight) / 60)
        self.assertAlmostEqual(data["researchWindow"]["approved"]["cultural"]["missingMinutes"],
                               6476.64 - (0.6 * edition_weight + 0.6 * school_meals_weight
                                          + nacher_weight + barsa_weight) / 60)
        self.assertEqual(axes["economic"]["time"]["missing"]["insufficient"], 137 * 60)
        verify(data)
        referendum_decisions = [d for d in data["researchWindow"]["decisions"]
                                if d["person"] == "Karel Haas"]
        self.assertEqual([(d["axis"], d["status"]) for d in referendum_decisions],
                         [("economic", "excluded"), ("cultural", "excluded")])
        referendum = referendum_decisions[0]["recording"]
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            people = db.execute("""SELECT person FROM reviewed_appearance
                                   WHERE recording = ? AND axis = 'economic' ORDER BY person""",
                                (referendum,)).fetchall()
        self.assertEqual(people, [("Karel Haas",), ("Libor Vondráček",)])
        water = next(d["recording"] for d in data["researchWindow"]["decisions"]
                     if d["person"] == "Marek Výborný" and d["axis"] == "economic")
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? AND person = ? ORDER BY axis""",
                              (water, "Marek Výborný")).fetchall()
            assessment = json.loads(db.execute("""SELECT document FROM public_assessment
                                WHERE id = 'kdu-csl-economic-2025'""").fetchone()[0])
        self.assertEqual([(axis, linked, json.loads(document)["status"])
                          for axis, linked, document in rows],
                         [("cultural", None, "excluded"),
                          ("economic", "kdu-csl-economic-2025", "relevant")])
        self.assertEqual((assessment["status"], assessment["score"]), ("scored", -1))
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? AND person = ? ORDER BY axis""",
                              (water, "Karel Tureček")).fetchall()
        self.assertEqual([(axis, linked, json.loads(document)["status"])
                          for axis, linked, document in rows],
                         [("cultural", None, "excluded"),
                          ("economic", "ano-economic-2025", "relevant")])
        uohs = "https://www.mujrozhlas.cz/rapi/view/episode/2f74e153-4af0-3643-a1b4-ee04e85a4588"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (uohs,)).fetchall()
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Ivan Bartoš", "cultural", None, "excluded"),
                          ("Ivan Bartoš", "economic", None, "excluded"),
                          ("Martin Kupec", "cultural", None, "excluded"),
                          ("Martin Kupec", "economic", None, "excluded")])
        letna = "https://www.mujrozhlas.cz/rapi/view/episode/bd52d21e-7f7c-312c-a753-e7c7398ff974"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (letna,)).fetchall()
            assessments = {
                row[0]: json.loads(row[1]) for row in db.execute(
                    """SELECT id, document FROM public_assessment
                       WHERE id IN ('svobodni-economic-2025',
                                    'milion-chvilek-economic-insufficient-2026',
                                    'milion-chvilek-cultural-2026')""")
            }
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Libor Vondráček", "cultural", "svobodni-cultural-2025", "relevant"),
                          ("Libor Vondráček", "economic", "svobodni-economic-2025", "relevant"),
                          ("Mariana Novotná Nachtigallová", "cultural", "milion-chvilek-cultural-2026", "relevant"),
                          ("Mariana Novotná Nachtigallová", "economic", "milion-chvilek-economic-insufficient-2026", "relevant")])
        self.assertEqual((assessments["svobodni-economic-2025"]["status"],
                          assessments["svobodni-economic-2025"]["score"]), ("scored", -2))
        self.assertEqual((assessments["milion-chvilek-cultural-2026"]["status"],
                          assessments["milion-chvilek-cultural-2026"]["score"]), ("scored", 1))
        self.assertEqual((assessments["milion-chvilek-economic-insufficient-2026"]["status"],
                          assessments["milion-chvilek-economic-insufficient-2026"]["score"]),
                         ("insufficient", None))
        refinery = "https://www.mujrozhlas.cz/rapi/view/episode/dbf61859-06a0-3ee3-b500-083ff873e5a5"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (refinery,)).fetchall()
            assessments = {
                row[0]: json.loads(row[1]) for row in db.execute(
                    """SELECT id, document FROM public_assessment
                       WHERE id IN ('jan-hrncir-economic-2026-08', 'spd-economic-2025', 'spd-cultural-2024',
                                    'top-09-economic-2026', 'top-09-cultural-2024')""")
            }
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Jan Hrnčíř", "cultural", None, "excluded"),
                          ("Jan Hrnčíř", "economic", "jan-hrncir-economic-2026-08", "relevant"),
                          ("Jan Jakob", "cultural", None, "excluded"),
                          ("Jan Jakob", "economic", "top-09-economic-2026", "relevant")])
        self.assertEqual({key: (review["status"], review["score"])
                          for key, review in assessments.items()},
                         {"jan-hrncir-economic-2026-08": ("scored", 1),
                          "spd-economic-2025": ("scored", -1),
                          "spd-cultural-2024": ("scored", -1),
                          "top-09-economic-2026": ("scored", -1),
                          "top-09-cultural-2024": ("scored", 1)})
        media = "https://www.mujrozhlas.cz/rapi/view/episode/5da6f1cf-91fe-3357-a329-9e920a63a3c9"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (media,)).fetchall()
            stan_cultural = json.loads(db.execute(
                "SELECT document FROM public_assessment WHERE id = 'stan-cultural-2025'").fetchone()[0])
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Josef Nerušil", "cultural", "spd-cultural-2024", "relevant"),
                          ("Josef Nerušil", "economic", "spd-economic-2025", "relevant"),
                          ("Zdena Kašparová", "cultural", "stan-cultural-2025", "relevant"),
                          ("Zdena Kašparová", "economic", "stan-economic-2025", "relevant")])
        self.assertEqual((stan_cultural["status"], stan_cultural["score"]), ("scored", 2))
        grolich = "https://www.mujrozhlas.cz/rapi/view/episode/16becca2-6d41-3640-af47-b7d3ec7a155e"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (grolich,)).fetchall()
            kdu_cultural = json.loads(db.execute(
                "SELECT document FROM public_assessment WHERE id = 'kdu-csl-cultural-2025'").fetchone()[0])
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Jan Grolich", "cultural", "kdu-csl-cultural-2025", "relevant"),
                          ("Jan Grolich", "economic", "kdu-csl-economic-2025", "relevant")])
        self.assertEqual((kdu_cultural["status"], kdu_cultural["score"]), ("scored", -2))
        inclusion = "https://www.mujrozhlas.cz/rapi/view/episode/0c77686f-03ae-326d-87c7-e723b7f634d5"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (inclusion,)).fetchall()
            assessments = {
                row[0]: json.loads(row[1]) for row in db.execute(
                    """SELECT id, document FROM public_assessment
                       WHERE id IN ('motoriste-sobe-economic-2025',
                                    'motoriste-sobe-cultural-2025',
                                    'ods-cultural-2026')""")
            }
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Miroslav Krejčí", "cultural", "motoriste-sobe-cultural-2025", "relevant"),
                          ("Miroslav Krejčí", "economic", "motoriste-sobe-economic-2025", "relevant"),
                          ("Renáta Zajíčková", "cultural", "ods-cultural-2026", "relevant"),
                          ("Renáta Zajíčková", "economic", "ods-economic-2026", "relevant")])
        self.assertEqual({key: (review["status"], review["score"])
                          for key, review in assessments.items()},
                         {"motoriste-sobe-economic-2025": ("scored", -1),
                          "motoriste-sobe-cultural-2025": ("scored", -1),
                          "ods-cultural-2026": ("scored", 1)})
        krnap = "https://www.mujrozhlas.cz/rapi/view/episode/f5f912dd-7a66-316f-9d4a-738f080323cf"
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            rows = db.execute("""SELECT person, axis, assessment, document FROM reviewed_appearance
                                 WHERE recording = ? ORDER BY person, axis""", (krnap,)).fetchall()
        self.assertEqual([(person, axis, linked, json.loads(document)["status"])
                          for person, axis, linked, document in rows],
                         [("Igor Červený", "cultural", None, "excluded"),
                          ("Igor Červený", "economic", "motoriste-sobe-economic-2025", "relevant")])
        data["researchWindow"]["decisions"][0]["slots"].pop()
        with self.assertRaisesRegex(ValueError, "reviewed transmissions"):
            verify(data)
        data = deepcopy(self.observed)
        next(d for d in data["researchWindow"]["decisions"] if d["person"] == "Renáta Zajíčková")["participantCount"] = 3
        with self.assertRaisesRegex(ValueError, "participant count"):
            verify(data)

    def test_observed_zero_minute_appearance_and_schedule_titles(self):
        # Two transmissions of one recording, with one external guest each.
        # The first has eight estimated minutes. The repeat has no measured time.
        day = date(2026, 11, 22)
        entries = source_entries(json.loads(FIXTURE.read_bytes()))
        schedule = source_url(day)
        source = "https://www.mujrozhlas.cz/fixture/interview"
        show = "Weekend interview"
        slots = [{k: row[k] for k in ("id", "start", "end", "repeat")} for row in entries[1:]]
        counts = dict(guests=1, episodes=1, airings=2, minutes=8)
        axis = dict(scoredMinutes=0, scoredGuests=0, firstAppearances=0, coverage=0, missingMinutes=4.8)
        coverage = {key: axis for key in ("economic", "cultural")}
        audit = dict(station="cro-plus", first=str(day - timedelta(days=29)), last=str(day),
                     archiveCounts=[[str(day), 3, 2700, 1, 0, 1]], scheduleDays=1, scheduleSlots=3,
                     **counts, shows={show: counts}, representedMinutes=0, organizationMinutes={},
                     approved=coverage, includingProposals=coverage)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("airtime", "broadcasts", "schedules", "windows"):
                (root / folder).mkdir()
            (root / "institutions.json").write_text("[]")
            (root / "organization-proposals.json").write_text("[]")
            (root / "2026-11.json").write_text(json.dumps({str(day): dict(counts=[3, 1, 0, 1, 2700], source=schedule)}))
            (root / "windows" / f"{day}.json").write_text(json.dumps(audit))
            (root / "broadcasts" / "fixture.json").write_text(json.dumps([
                dict(show=show, date=str(day), topic="Fixture", source=source, organizations=[], slots=slots)]))
            write_evidence(FIXTURE.parent, day, day, root / "schedules" / f"{day}.csv")
            with (root / "airtime" / f"{day}.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(("show", "airing", "start", "end", "external_guests", "external_minutes",
                                 "episode_source", "schedule_source"))
                for slot, minutes in zip(slots, (8, 0)):
                    writer.writerow((show, slot["id"], slot["start"], slot["end"], 1, minutes, source, schedule))
            with closing(connect(":memory:")) as db:
                data = json.loads(json.dumps(build(db, day, "observed", root, research_dir=root), default=json_value))
        result = verify(data)
        self.assertEqual(result["archivedSchedule"], {"days": 1, "titles": 2, "matched": 2})
        self.assertEqual((result["airingsWithExternalGuests"], result["airingsWithPositiveMinutes"],
                          result["estimatedMinutes"]), (2, 1, 8))
        with closing(sqlite3.connect(":memory:")) as db:
            populate(db, data)
            self.assertEqual(db.execute("""SELECT t.external_guests, t.minutes, s.title FROM airtime t
                              JOIN schedule_entry s ON t.slot_id=s.id WHERE t.slot_id=13""").fetchone(), (1, 0, show))
        corrupted = deepcopy(data)
        corrupted["airtime"][1]["externalGuests"] = 0
        with self.assertRaisesRegex(ValueError, "airings"):
            verify(corrupted)
        data["programmeInventory"][show]["withExternal"] -= 1
        data["programmeInventory"]["Morning bulletin"]["withExternal"] += 1
        with self.assertRaisesRegex(ValueError, "ČRo title"):
            verify(data)

    def test_interview_core_subtracts_only_matched_parts_of_an_insert(self):
        # Union [10, 30) + [40, 45) is 25 s. The insert [27, 42) covers 3 + 2 of them.
        window = dict(intro=[0, 10], exit=[50, 60], matchedReferenceWindows=[[10, 22], [17, 30], [40, 45]],
                      recordedInsertWindows=[[27, 42]], verifiedCoreSeconds=20)
        self.assertEqual(verify_interview_seconds(window), 20)
        with self.assertRaisesRegex(ValueError, "verifiedCoreSeconds"):
            verify_interview_seconds(dict(window, verifiedCoreSeconds=10))
        with self.assertRaisesRegex(ValueError, "outside"):
            verify_interview_seconds(dict(window, matchedReferenceWindows=[[10, 51]]))

    def test_observed_withheld_index_cannot_be_replaced_with_zero(self):
        sample = deepcopy(self.observed)
        sample["views"]["prehled"]["filters"]["externi"]["summary"]["axes"]["economic"]["time"]["index"] = 0
        with self.assertRaisesRegex(ValueError, "index"):
            verify(sample)

    def test_reviewed_claims_cannot_reuse_one_guests_credit(self):
        day = "2026-11-27"
        url = "https://plus.rozhlas.cz/test"
        episode = dict(source=url, creditSource=url, date=day, slots=[{"id": 1}])
        claim = dict(recording=url, axis="economic", source=url, date=day, quote="Fixture quotation",
                     reason="Fixture scope", author="Fixture author", origin="test", ruleVersion="test",
                     reviewedAt=day, status="excluded")
        contributions = dict(assessments=[], appearances=[dict(claim, person=person) for person in ("A", "B")])
        timings = [dict(recording=url, externalGuests=1, slotId=1, minutes=1)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "reviewed-contributions.json").write_text(json.dumps(contributions))
            with self.assertRaisesRegex(ValueError, "Reviewed shares exceed transmission weight"):
                reviewed_window(root, {"minutes": 100}, [episode], timings, {}, complete=True)

    def test_relevance_correction_replaces_weight_once_including_repeats(self):
        day = "2026-11-27"
        url = "https://plus.rozhlas.cz/test"
        episode = dict(source=url, creditSource=url, date=day, slots=[{"id": 1}, {"id": 2}])
        prior = dict(recording=url, axis="economic", source=url, date=day, quote="Original quotation",
                     reason="Original scope", author="Fixture author", origin="test", ruleVersion="test",
                     person="A", reviewedAt=day, status="excluded", revision=1)
        current = dict(prior, quote="Another quotation", correctionReason="Additional published context",
                       status="relevant", assessment=None, revision=2, previousRevision=1)
        timings = [dict(recording=url, externalGuests=1, slotId=slot, minutes=20) for slot in (1, 2)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "reviewed-contributions.json"

            def measure(appearances):
                path.write_text(json.dumps(dict(assessments=[], appearances=appearances)))
                audit = dict(minutes=100, approved={"economic": {}})
                summary = dict(axes={"economic": {}})
                reviewed_window(root, audit, [episode], timings, summary, complete=True)
                return audit["decisions"], summary["axes"]["economic"]["time"]

            _, initial = measure([prior])
            self.assertEqual((initial["eligible"], initial["excluded"]), (3600, 2400))
            decisions, corrected = measure([prior, current, current])
            self.assertEqual((corrected["eligible"], corrected["excluded"]), (6000, 0))
            self.assertEqual(corrected["missing"]["insufficient"], 2400)
            decision, = decisions
            self.assertEqual(decision["slots"], [1, 2])
            self.assertEqual(len(decision["corrections"]), 1)
            with self.assertRaisesRegex(ValueError, "Stale contribution correction"):
                measure([prior, dict(current, revision=3, previousRevision=2)])
            with self.assertRaisesRegex(ValueError, "A contribution revision is immutable"):
                measure([prior, current, dict(current, correctionReason="Different explanation")])

    def test_assessment_correction_recalculates_same_credits_without_changing_eligibility(self):
        day = "2026-11-27"
        url = "https://plus.rozhlas.cz/test"
        rows = json.loads((ROOT / "data/research/text-batches/2026-11-24.json").read_text())["assessments"]
        original, revised = [row for row in rows if row["axis"] == "economic"][-2:]
        # A synthetic edition documents institutional representation on existing test weights.
        original = {key: value for key, value in original.items()
                    if key not in ("previousRevision", "correctionReason", "correctionSource")}
        episode = dict(source=url, creditSource=url, date=day, organizations=["Alarm"],
                       slots=[{"id": 1}, {"id": 2}])
        claim = dict(recording=url, axis="economic", source=url, date=day, quote="Fixture quotation",
                     reason="Fixture scope", author="Fixture author", origin="test", ruleVersion="test",
                     person="A", reviewedAt=day, status="relevant", revision=1,
                     capacity="institution", organization="Alarm", assessment=original["id"])
        timings = [dict(recording=url, externalGuests=1, slotId=slot, minutes=20) for slot in (1, 2)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "reviewed-contributions.json"

            def measure(assessments):
                path.write_text(json.dumps(dict(assessments=assessments, appearances=[claim])))
                audit = dict(minutes=100, approved={"economic": {}})
                summary = dict(axes={"economic": {}})
                reviewed_window(root, audit, [episode], timings, summary, complete=True)
                return summary["axes"]["economic"]["time"]

            initial = measure([original])
            corrected = measure([original, revised, original, revised])
            self.assertEqual((initial["bins"][1], corrected["bins"][1], corrected["bins"][2]), (2400, 0, 2400))
            for field in ("coverage", "eligible", "excluded", "guests"):
                self.assertEqual(initial[field], corrected[field])
            with self.assertRaisesRegex(ValueError, "Stale assessment correction"):
                measure([original, dict(revised, previousRevision=3, revision=4)])
            with self.assertRaisesRegex(ValueError, "immutable"):
                measure([original, revised, dict(revised, correctionReason="Different explanation")])
            with self.assertRaisesRegex(ValueError, "changes its owner or axis"):
                measure([original, dict(revised, subject="another")])
            with self.assertRaisesRegex(ValueError, "Assessment does not apply"):
                measure([original, dict(revised, since="2026-11-28")])
            with self.assertRaisesRegex(ValueError, "Unpublishable assessment"):
                current_assessments([original, dict(revised, publishable=False)])

    def test_independent_checker_rejects_wrong_displayed_excluded_weight(self):
        sample = deepcopy(self.observed)
        reading = sample["views"]["prehled"]["filters"]["externi"]["summary"]["axes"]["economic"]["time"]
        reading["excluded"] = 0
        with self.assertRaisesRegex(ValueError, "displayed excluded weight"):
            verify(sample)

    def test_scored_premiere_requires_the_original_slot_and_both_sources(self):
        for change in ("repeat", "programme", "unknown"):
            with self.subTest(change=change):
                sample = deepcopy(self.observed)
                decision = next(d for d in sample["researchWindow"]["decisions"] if d["person"] == "Patrik Nacher")
                if change == "repeat":
                    decision["premiereSlot"] = next(slot for slot in decision["slots"] if slot != decision["premiereSlot"])
                elif change == "programme":
                    del sample["scheduleEntries"][decision["date"]]
                else:
                    term = next(row for row in sample["airtime"] if row["slotId"] == decision["premiereSlot"])
                    term["kind"] = "unknown"
                with self.assertRaisesRegex(ValueError, "reviewed premiere"):
                    verify(sample)

    def test_independent_checker_rejects_changes_to_editorial_weights_and_applied_scores(self):
        self.assertIsNotNone(verify(self.demo)["axes"]["economic"])
        for change, diagnostic in (("seconds", "seconds"), ("assessment", "axes"), ("index", "index"),
                                   ("reasons", "reasons"), ("segments", "seconds|identities")):
            with self.subTest(change=change):
                release = deepcopy(self.demo)
                station = release["views"]["prehled"]["filters"]["externi"]
                row = next(r for r in station["credits"] if r["seconds"] > 0)
                reading = station["summary"]["axes"]["economic"]["time"]
                if change == "seconds":
                    row["seconds"] += 10
                elif change == "assessment":
                    row["axes"]["economic"]["assessment"] = "other"
                elif change == "index":
                    reading["index"] = None
                elif change == "reasons":
                    reading["reasons"] = ["coverage"]
                else:
                    release["records"]["airing"][row["airing"]]["segments"][0]["end"] -= 60
                with self.assertRaisesRegex(ValueError, diagnostic):
                    verify(release)

    def test_historical_value_and_filtered_show_credits_are_checked_separately_from_headline(self):
        data = deepcopy(self.demo)
        sel = data["views"]["porad/rozhovor"]["filters"]["hoste"]
        point = next(p for p in sel["trend"][:-1] if p["economic"] is not None)
        point["economic"] += 0.1
        with self.assertRaisesRegex(ValueError, "porad/rozhovor/hoste"):
            verify(data)
        data = deepcopy(self.demo)
        data["views"]["osoba/a"]["filters"]["externi"]["credits"].clear()
        with self.assertRaisesRegex(ValueError, "osoba/a"):
            verify(data)

    def test_truncated_station_history_with_valid_latest_point(self):
        for snapshot in (self.observed, self.demo):
            data = deepcopy(snapshot)
            selection = data["views"]["prehled"]["filters"]["externi"]
            if "trendWindow" in selection:
                points = data["emptyTrends"][str(selection["trendWindow"])]
            else:
                points = selection["trend"]
            with self.subTest(mode=data["mode"]):
                del points[:-1]
                with self.assertRaisesRegex(ValueError, "history length"):
                    verify(data)

    def test_source_schedule_validates_types_before_deduplicating(self):
        raw = json.loads(FIXTURE.read_bytes())["data"][0]
        for field, value in (("id", True), ("repetition", 0), ("edition", False),
                             ("edition", {"id": True}), ("title", " ")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                source_entries({"data": [dict(raw, **{field: value}), raw]})
        for absent in (None, [], {}, {"id": None}):
            self.assertIsNone(source_entries({"data": [dict(raw, edition=absent)]})[0]["showId"])
        unknown = {key: value for key, value in raw.items() if key not in ("edition", "repetition")}
        entry, = source_entries({"data": [unknown, unknown]})
        self.assertIsNone(entry["repeat"])
        self.assertIsNone(entry["showId"])
        with self.assertRaisesRegex(ValueError, "empty source schedule"):
            source_entries({"data": []})

    def test_independent_source_comparison_catches_one_minute_shift_with_same_duration(self):
        day = date(2026, 11, 22)
        raw = json.loads(FIXTURE.read_bytes())
        entries = source_entries(raw)
        # A 10 min item overlaps a 23 min item by 3 min. The last 20 min item contributes
        # only its first 15 min before midnight, giving 10 + 23 - 3 + 15 = 45 min.
        data = {"mode": "observed", "days": [{"date": str(day), "available": True, "slots": 3, "repeatSlots": 1,
                "unknownRepeatSlots": 0, "missingShowId": 1, "coveredSeconds": 2700, "secondsInDay": 86400,
                "source": source_url(day)}],
                "broadcasts": [{"slots": [dict(id=12, start=entries[1]["start"], end=entries[1]["end"],
                                               repeat=False, source=source_url(day))]}]}
        data["excerpts"] = [dict(slotId=11, start=entries[0]["start"], schedule=source_url(day),
                                segments=[dict(aircheck=dict(slotId=13, start=entries[2]["start"]))])]
        self.assertEqual(verify_day(data, day, entries)["matched"], 1)
        for field, value in (("repeat", 0), ("title", " "), ("showId", True)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_day(data, day, [entries[0], dict(entries[1], **{field: value}), entries[2]])
        data["excerpts"][0]["segments"][0]["aircheck"]["slotId"] = 12
        with self.assertRaisesRegex(ValueError, "partial audio slot 12"):
            verify_day(data, day, entries)
        data["excerpts"] = []
        data["broadcasts"][0]["slots"][0].update(start="2026-11-22T08:08:00+01:00", end="2026-11-22T08:31:00+01:00")
        with self.assertRaisesRegex(ValueError, "ČRo slot 12"):
            verify_day(data, day, entries)

    def test_demo_schedule_prague_midnight_overlap_and_fall_back(self):
        last = date(2026, 10, 25)
        pack = demo_pack(last)
        ep = pack["episode"][0]
        ep["made"] = str(last - timedelta(days=1))
        pack["episode"] = [ep]
        air = pack["airing"][0]
        # Prague 23:50 on Sat to 03:10 on Sun: 10 min on Sat, 250 min on the 25-hour Sunday.
        air.update(start="2026-10-24T21:50:00+00:00", end="2026-10-25T02:10:00+00:00",
                   segments=[dict(start=0, end=15600, people=["a"], complete=True, estimated=True)])
        duplicate = dict(air, id="overlap", kind="unknown")
        other_station = dict(air, id="other-station", station="elsewhere")
        pack["airing"] = [air, duplicate, other_station]
        result = edition("demo", pack, last)
        saturday, sunday = result["days"][-2:]
        self.assertEqual((saturday["coveredSeconds"], saturday["slots"]), (600, 2))
        self.assertEqual((sunday["coveredSeconds"], sunday["slots"], sunday["secondsInDay"]), (15000, 0, 90000))
        external = result["views"]["prehled"]["filters"]["externi"]["summary"]
        self.assertEqual(external["seconds"], 15600)
        self.assertIsNone(verify(result)["axes"]["economic"])


class ScheduleEvidenceTests(unittest.TestCase):
    def test_programme_presenters_survive_without_an_edition_match_and_replay_the_source(self):
        day = "2026-12-05"
        result = edition("observed", end=date.fromisoformat(day))
        credits = result["programmePresenters"][day]
        self.assertEqual([credit["slotId"] for credit in credits],
                         [21441072, 21441075, 21441077, 21441079])
        matched = {slot["id"] for episode in result["broadcasts"] for slot in episode["slots"]}
        self.assertTrue(all(credit["slotId"] not in matched for credit in credits))

        # Isolate programme presenter text from unrelated episode quotations.
        replay = {"broadcasts": [], "programmePresenters": {day: credits}}
        source = {"data": [{"id": credit["slotId"], "description": "Ranní Plus. " + credit["quote"]}
                           for credit in credits]}
        compare_programme_text(replay, day, source)
        source["data"][0]["description"] = "Ranní Plus. Hostem je Renata Kropáčková."
        with self.assertRaisesRegex(ValueError, "programme presenter quotation changed"):
            compare_programme_text(replay, day, source)

    def test_projection_is_repeatable_and_failed_refresh_preserves_previous_file(self):
        day = date(2026, 11, 22)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            target = directory / "public.csv"
            source = directory / f"{day}.json"
            raw = json.loads(FIXTURE.read_bytes())
            raw["data"][0]["description"] = "private-marker"
            source.write_text(json.dumps(raw))
            write_evidence(directory, day, day, target)
            before = target.read_bytes()
            with self.assertRaisesRegex(ValueError, "distinct"):
                write_evidence(directory, day, day, source)
            self.assertEqual(json.loads(source.read_bytes()), raw)
            self.assertNotIn(b"private-marker", before)
            write_evidence(directory, day, day, target)
            self.assertEqual(before, target.read_bytes())
            with self.assertRaises(FileNotFoundError):
                write_evidence(directory, day, day + timedelta(days=1), target)
            self.assertEqual(before, target.read_bytes())
            source.write_text('{"data":[]}')
            with self.assertRaises(ValueError):
                write_evidence(directory, day, day, target)
            self.assertEqual(before, target.read_bytes())
