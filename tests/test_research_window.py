from copy import deepcopy
from collections import Counter
from datetime import date
import csv
import hashlib
import json
import unittest

from slantindex.analysis import contributions, window_rows
from slantindex.archive import connect
from slantindex.broadcasts import observed_broadcasts
from slantindex.demo import demo_pack
from slantindex.editorial import catalog, import_pack
from slantindex.release import ROOT
from slantindex.research_window import axis_totals, projected_rows
from slantindex.reviewed_contributions import current_appearances, current_assessments, reviewed_window
from slantindex.schedule import STATION, day_bounds


class ResearchWindowTests(unittest.TestCase):
    def test_projection_keeps_unscored_minutes_and_never_changes_reviews(self):
        pack = demo_pack(date(2026, 11, 27))
        with connect(":memory:") as db:
            import_pack(db, pack)
            records = catalog(db)
        candidate = records["assessment"]["ustav-economic"]
        candidate.update(decision="pending", publishable=False)
        rows = window_rows(contributions(records, STATION), day_bounds(date(2026, 10, 29))[0],
                           day_bounds(date(2026, 11, 27))[1], ("guest", "commentator"))
        expected = sum(r["seconds"] for r in rows if r["represents"] == "ustav") / 60
        approved = axis_totals(rows, "economic")
        projected = axis_totals(projected_rows(rows, records), "economic")
        self.assertEqual(projected["scoredMinutes"] - approved["scoredMinutes"], expected)
        self.assertEqual(candidate["decision"], "pending")
        self.assertEqual(axis_totals(rows, "economic"), approved)
        records["assessment"]["other"] = deepcopy(candidate)
        self.assertEqual(axis_totals(projected_rows(rows, records), "economic"), approved)
        candidate["decision"] = "approved"  # A private decision still takes precedence.
        self.assertEqual(axis_totals(projected_rows(rows, records), "economic"), approved)

    def test_observed_sample_denominators(self):
        window = json.loads((ROOT/"data/research/windows/2026-11-27.json").read_text())
        self.assertEqual(sum(s["minutes"] for s in window["shows"].values()), window["minutes"])
        self.assertAlmostEqual(sum(window["organizationMinutes"].values()), window["representedMinutes"])
        self.assertEqual(sum(d[1] for d in window["archiveCounts"]), window["scheduleSlots"])
        self.assertEqual(len(window["archiveCounts"]), window["scheduleDays"])
        with (ROOT/"data/research/airtime/2026-11-27.csv").open() as file:
            airings = list(csv.DictReader(file))
        self.assertEqual(len({a["airing"] for a in airings}), len(airings))
        external = [a for a in airings if int(a["external_guests"])]
        self.assertEqual(len(external), window["airings"])
        self.assertEqual(len({a["episode"] for a in external}), window["episodes"])
        self.assertEqual(sum(float(a["external_minutes"]) for a in external), window["minutes"])
        for axis, totals in window["includingProposals"].items():
            self.assertAlmostEqual(totals["missingMinutes"],
                                   max(0, 0.6 * window["minutes"] - totals["scoredMinutes"]))
            self.assertEqual(window["approved"][axis]["scoredMinutes"], 0)

    def test_recordings_and_monthly_ledger_match_on_source_and_both_timestamps(self):
        source = ROOT / "data/research"
        last = date(2026, 11, 27)
        records = observed_broadcasts(source / "broadcasts", date(2026, 10, 29), last)
        linked = {s["id"]: (s["start"], s["end"], ep["source"], s["source"])
                  for ep in records for s in ep["slots"]}
        with (source / "airtime" / f"{last}.csv").open() as f:
            ledger = {int(row["airing"].removeprefix("cro-")): (
                row["start"], row["end"], row["episode_source"], row["schedule_source"]) for row in csv.DictReader(f)}
        for key, evidence in linked.items():
            self.assertEqual(ledger[key], evidence)
        inventory = source / "programy" / f"{last}.csv"
        if inventory.exists():
            with inventory.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(sum(int(r["matched_recording"]) for r in rows), len(linked))
            self.assertEqual(ledger, linked)

    def test_school_meals_roundtable_has_four_guests_and_axis_exclusions(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/5b7f5772-ca86-3456-aaca-36d289cda448"
        broadcasts = json.loads((source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        expected = {"Jana Berkovcová", "Michaela Šebelová", "Vlastimil Válek", "Miroslav Krejčí"}
        self.assertEqual({credit["name"] for credit in episode["guestCredits"]}, expected)
        self.assertEqual(len(episode["slots"]), 1)
        self.assertFalse(episode["slots"][0]["repeat"])

        reviews = json.loads((source / "reviewed-contributions.json").read_text())["appearances"]
        decisions = [item for item in reviews if item["recording"] == recording]
        self.assertEqual(len(decisions), 8)
        self.assertEqual({item["person"] for item in decisions}, expected)
        self.assertEqual({item["axis"] for item in decisions}, {"economic", "cultural"})
        self.assertEqual({item["status"] for item in decisions}, {"excluded"})
        self.assertEqual({item["assessment"] for item in decisions}, {None})
        self.assertEqual({(item["creditMethod"], item["participantCount"]) for item in decisions},
                         {("equal-share", 4)})
        for item in decisions:
            self.assertEqual(item["source"], item["scopeSource"])
            self.assertTrue(item["quote"].strip() and item["reason"].strip())

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        represented = {profile["name"] for profile in profiles
                       if any(appearance.get("archiveUrl") == recording for appearance in profile["appearances"])}
        self.assertEqual(represented, expected)

    def test_prague_toll_interview_applies_stan_economic_score(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/64b00e0e-74fe-39ee-92fe-42b361b4b450"
        broadcasts = json.loads((source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [
            {"name": "Petr Hlaváček", "capacity": "nastupující primátor Prahy za STAN"}
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383541, False), (21383568, True)])

        reviews = json.loads((source / "reviewed-contributions.json").read_text())["appearances"]
        decisions = sorted((item for item in reviews if item["recording"] == recording),
                           key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "excluded", None),
                          ("economic", "relevant", "stan-economic-2025")])
        self.assertNotIn("creditMethod", decisions[0])
        self.assertNotIn("participantCount", decisions[0])
        self.assertEqual(decisions[0]["source"], decisions[0]["scopeSource"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Petr Hlaváček")
        appearance = next(item for item in profile["appearances"] if item["archiveUrl"] == recording)
        self.assertEqual(appearance["institution"], "stan")
        self.assertIn("nikoli host", appearance["roleNote"])

        pictures = json.loads((source / "profile-images.json").read_text())
        portrait = pictures["petr-hlavacek"]
        self.assertEqual(portrait["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" / portrait["image"].lstrip("/")).is_file())

    def test_extremism_interview_applies_muni_cultural_score(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/a80bef9a-196c-39e4-bc6a-4d9932557120"
        broadcasts = json.loads((source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [{
            "name": "Miroslav Mareš",
            "capacity": "odborník na extremismus z Fakulty sociálních studií Masarykovy univerzity",
        }])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383500, False), (21383550, True), (21383569, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "relevant", "masarykova-univerzita-cultural-2026"),
                          ("economic", "excluded", None)])
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "masarykova-univerzita-cultural-2026")
        self.assertEqual((assessment["organization"], assessment["score"], assessment["decision"]),
                         ("Masarykova univerzita", 1, "approved"))
        self.assertTrue(assessment["publishable"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Miroslav Mareš")
        appearance = next(item for item in profile["appearances"] if item["archiveUrl"] == recording)
        self.assertEqual(appearance["institution"], "masarykova-univerzita")
        self.assertIn("nikoli jako hosté", appearance["roleNote"])
        self.assertIn("nejde o Marešovo osobní skóre", appearance["cultural"])

        pictures = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(pictures["miroslav-mares"]["license"], "CC BY 2.5")
        self.assertEqual(pictures["masarykova-univerzita"]["license"], "Public domain")
        for key in ("miroslav-mares", "masarykova-univerzita"):
            self.assertTrue((ROOT / "site/public" / pictures[key]["image"].lstrip("/")).is_file())

    def test_eu_communication_roundtable_has_five_guests_and_axis_decisions(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/0e9d24ba-32e4-3039-bbb3-bef9882c8e48"
        broadcasts = json.loads((source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        expected = {"Markéta Gregorová", "Alexandr Vondra", "Klára Dostálová",
                    "Danuše Nerudová", "Nikola Bartůšek"}
        self.assertEqual({credit["name"] for credit in episode["guestCredits"]}, expected)
        self.assertEqual(episode["organizations"], ["Piráti", "ODS", "ANO", "STAN"])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383506, False)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"] if item["recording"] == recording]
        self.assertEqual(len(decisions), 10)
        self.assertEqual({item["person"] for item in decisions}, expected)
        self.assertEqual({item["axis"] for item in decisions}, {"economic", "cultural"})
        self.assertEqual(sum(item["status"] == "relevant" for item in decisions), 2)
        self.assertEqual(sum(item["status"] == "excluded" for item in decisions), 8)
        self.assertEqual({(item["creditMethod"], item["participantCount"]) for item in decisions},
                         {("equal-share", 5)})
        applied = {(item["person"], item["assessment"]) for item in decisions
                   if item["status"] == "relevant"}
        self.assertEqual(applied, {("Klára Dostálová", "ano-economic-2025"),
                                   ("Danuše Nerudová", "stan-economic-2025")})
        for item in decisions:
            self.assertTrue(item["quote"].strip() and item["reason"].strip())
            if item["status"] == "excluded":
                self.assertEqual(item["source"], item["scopeSource"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        represented = {profile["name"] for profile in profiles
                       if any(appearance.get("archiveUrl") == recording
                              for appearance in profile["appearances"])}
        self.assertEqual(represented, expected)
        bartusek = next(profile for profile in profiles if profile["name"] == "Nikola Bartůšek")
        appearance = next(item for item in bartusek["appearances"]
                          if item.get("archiveUrl") == recording)
        self.assertIsNone(appearance["institution"])
        self.assertIn("nezávislost od 23. dubna 2026", appearance["roleNote"])

        pictures = json.loads((source / "profile-images.json").read_text())
        for key in ("alexandr-vondra", "marketa-gregorova", "nikola-bartusek"):
            self.assertEqual(pictures[key]["license"], "Podmínky Evropského parlamentu")
            self.assertTrue((ROOT / "site/public" / pictures[key]["image"].lstrip("/")).is_file())

    def test_senate_leadership_repeat_applies_mup_cultural_score(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/49efab15-f32e-34ac-aedd-6c35a731c230"
        broadcasts = json.loads((source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [{
            "name": "Petr Just",
            "capacity": "politolog Metropolitní univerzity Praha",
        }])
        self.assertEqual(episode["organizations"], ["Metropolitní univerzita Praha"])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383518, True), (21383572, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "relevant", "metropolitni-univerzita-praha-cultural-2024"),
                          ("economic", "excluded", None)])
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "metropolitni-univerzita-praha-cultural-2024")
        self.assertEqual((assessment["organization"], assessment["score"], assessment["decision"]),
                         ("Metropolitní univerzita Praha", 1, "approved"))
        self.assertTrue(assessment["publishable"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Petr Just")
        appearance = next(item for item in profile["appearances"] if item["archiveUrl"] == recording)
        self.assertEqual(appearance["institution"], "metropolitni-univerzita-praha")
        self.assertIn("Zita Senková pořad moderuje", appearance["roleNote"])
        self.assertIn("nejde o Justovo osobní skóre", appearance["cultural"])

        pictures = json.loads((source / "profile-images.json").read_text())
        for key in ("petr-just", "metropolitni-univerzita-praha"):
            self.assertEqual(pictures[key]["license"], "CC BY-SA 4.0")
            self.assertTrue((ROOT / "site/public" / pictures[key]["image"].lstrip("/")).is_file())

    def test_historical_explainers_exclude_both_axes_without_institution_score(self):
        source = ROOT / "data/research"
        recordings = {
            "https://www.mujrozhlas.cz/rapi/view/episode/24232220-86b2-37cd-be3b-53ce62db9f74":
                [(21382062, False), (21382088, True), (21382191, True), (21382584, True)],
            "https://www.mujrozhlas.cz/rapi/view/episode/657523bd-bda5-3c8a-95b5-0cddd02a15ad":
                [(21383554, False), (21383580, True)],
        }
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] in recordings]

        self.assertEqual(len(decisions), 4)
        self.assertEqual({item["person"] for item in decisions}, {"Jan Kalous"})
        self.assertEqual({item["axis"] for item in decisions}, {"economic", "cultural"})
        self.assertEqual({item["status"] for item in decisions}, {"excluded"})
        self.assertEqual({item["assessment"] for item in decisions}, {None})
        self.assertEqual({item["capacity"] for item in decisions}, {"independent"})
        self.assertEqual({item["organization"] for item in decisions}, {None})
        for recording, slots in recordings.items():
            episode = next(item for item in broadcasts if item["source"] == recording)
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], slots)
        for item in decisions:
            self.assertEqual(item["source"], item["scopeSource"])
            self.assertTrue(item["quote"].strip() and item["reason"].strip())

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Jan Kalous")
        self.assertEqual({appearance["archiveUrl"] for appearance in profile["appearances"]},
                         set(recordings))
        self.assertTrue(all(appearance["institution"] is None
                            for appearance in profile["appearances"]))
        self.assertTrue(all("nejde o další hosty" in appearance["roleNote"]
                            for appearance in profile["appearances"]))
        self.assertIn("není kopírován", profile["portraitNote"]["text"])

    def test_miklosko_applies_kdh_cultural_score_and_excludes_economics(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/32007455-864d-3adc-ac79-9639653ad69d"
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["organizations"], ["KDH"])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21382876, False), (21382900, True), (21382954, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "relevant", "kdh-cultural-2026"),
                          ("economic", "excluded", None)])
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "kdh-cultural-2026")
        self.assertEqual((assessment["organization"], assessment["score"], assessment["decision"]),
                         ("KDH", -1, "approved"))
        self.assertTrue(assessment["publishable"])
        economic_assessment = next(item for item in reviewed["assessments"]
                                   if item["id"] == "kdh-economic-2026")
        self.assertEqual((economic_assessment["organization"],
                          economic_assessment["score"], economic_assessment["decision"]),
                         ("KDH", -1, "approved"))
        self.assertEqual(economic_assessment["since"], "2026-02-11")

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "František Mikloško")
        appearance = next(item for item in profile["appearances"]
                          if item["archiveUrl"] == recording)
        self.assertEqual(appearance["institution"], "kdh")
        self.assertIn("ekonomické skóre KDH −1 se na tuto účast nepoužije",
                      appearance["economic"])
        self.assertIn("nejde o osobní skóre", appearance["cultural"])
        self.assertIn("oprávněním k převzetí", profile["portraitNote"]["text"])

    def test_pirati_cultural_score_does_not_override_excluded_appearances(self):
        source = ROOT / "data/research"
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "pirati-cultural-2025")
        self.assertEqual((assessment["organization"], assessment["score"],
                          assessment["decision"], assessment["since"]),
                         ("Piráti", 2, "approved", "2025-09-02"))
        self.assertTrue(assessment["publishable"])

        names = {"Ivan Bartoš", "Markéta Gregorová"}
        decisions = [item for item in reviewed["appearances"]
                     if item["person"] in names and item["axis"] == "cultural"]
        self.assertEqual({(item["person"], item["status"], item["assessment"])
                          for item in decisions},
                         {(name, "excluded", None) for name in names})

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        for name in names:
            profile = next(item for item in profiles if item["name"] == name)
            cultural = profile["appearances"][0]["cultural"].lower()
            self.assertIn("kulturní skóre pirátů +2 se", cultural)
            self.assertIn("nepoužije", cultural)

    def test_centre_score_and_holub_profile_do_not_invent_guest_minutes(self):
        source = ROOT / "data/research"
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "centrum-verejnych-financi-economic-2025")
        self.assertEqual((assessment["organization"], assessment["score"], assessment["decision"]),
                         ("Centrum veřejných financí", 1, "approved"))
        self.assertFalse(any(item["person"] == "Tomáš Holub"
                             for item in reviewed["appearances"]))

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Tomáš Holub")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "centrum-verejnych-financi")
        self.assertIn("Skóre +1 patří Centru veřejných financí", appearance["economic"])
        self.assertIn("zastupování centra zůstává nedoložené", appearance["economic"])
        self.assertIn("nemá přidělenou časovou váhu", appearance["cultural"])
        self.assertIn("oprávnění k jejímu převzetí", profile["portraitNote"]["text"])

    def test_kdu_economic_revision_is_consistent_across_guest_profiles(self):
        source = ROOT / "data/research"
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "kdu-csl-economic-2025")
        self.assertEqual((assessment["score"], assessment["status"], assessment["revision"]),
                         (-1, "scored", 2))
        self.assertEqual(assessment["evidence"]["author"], "KDU-ČSL")

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        for person in ("Marek Výborný", "Jan Grolich"):
            profile = next(item for item in profiles if item["name"] == person)
            appearance = next(item for item in profile["appearances"]
                              if item["institution"] == "kdu-csl")
            self.assertIn("KDU-ČSL −1", appearance["economic"])
            self.assertIn("osobní skóre", appearance["economic"])

    def test_scheinherr_applies_praha_sobe_economic_score_and_excludes_culture(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/6c185866-20db-339e-9f8b-07d05b0fa3d1"
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["organizations"], ["Praha sobě"])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21383735, False), (21383759, True), (21383811, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "excluded", None),
                          ("economic", "relevant", "praha-sobe-economic-2026")])
        economic = next(item for item in reviewed["assessments"]
                        if item["id"] == "praha-sobe-economic-2026")
        cultural = next(item for item in reviewed["assessments"]
                        if item["id"] == "praha-sobe-cultural-insufficient-2026")
        self.assertEqual((economic["organization"], economic["score"], economic["decision"]),
                         ("Praha sobě", 1, "approved"))
        self.assertEqual((cultural["score"], cultural["status"]), (None, "insufficient"))

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["name"] == "Adam Scheinherr")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "praha-sobe")
        self.assertIn("nejde o osobní skóre", appearance["economic"])
        self.assertIn("dvě reprízy", appearance["roleNote"])

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["adam-scheinherr"]["license"], "CC BY 4.0")
        self.assertEqual(images["praha-sobe"]["license"], "Public domain")

    def test_court_appeal_debate_profiles_both_guests_and_excludes_both_axes(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/d1ede21b-1325-3ab2-b75a-b805ae7c99fd"
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [
            {"name": "Eva Decroix",
             "capacity": "poslankyně ODS a bývalá ministryně spravedlnosti"},
            {"name": "Zdeněk Koudelka",
             "capacity": "náměstek ministra spravedlnosti za Trikoloru"},
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21381597, False), (21381627, True),
                          (21381662, True), (21381682, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({item["person"] for item in decisions},
                         {"Eva Decroix", "Zdeněk Koudelka"})
        self.assertEqual({item["axis"] for item in decisions}, {"economic", "cultural"})
        self.assertEqual({(item["status"], item["assessment"]) for item in decisions},
                         {("excluded", None)})
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        for item in decisions:
            self.assertEqual(item["source"], item["scopeSource"])
            self.assertTrue(item["quote"].strip() and item["reason"].strip())

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        decroix = next(item for item in profiles if item["id"] == "eva-decroix")
        koudelka = next(item for item in profiles if item["id"] == "zdenek-koudelka")
        self.assertEqual(decroix["appearances"][0]["institution"], "ods")
        self.assertEqual(koudelka["appearances"][0]["institution"], "trikolora")
        self.assertIn("tři programově doložené reprízy",
                      koudelka["appearances"][0]["roleNote"])
        self.assertIn("Oprávnění", koudelka["portraitNote"]["text"])
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual({(item["guest"], item["institution"]) for item in affiliations
                          if item["guest"] in {"eva-decroix", "zdenek-koudelka"}},
                         {("eva-decroix", "ods"),
                          ("zdenek-koudelka", "trikolora")})
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["trikolora-economic-2022"]["score"],
                          assessments["trikolora-cultural-2022"]["score"]), (-2, -1))
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["eva-decroix"]["license"], "CC BY 4.0")
        self.assertEqual(images["trikolora"]["license"], "Public domain")
        for key in ("eva-decroix", "trikolora"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_jan_bures_has_csob_credit_and_axis_specific_decisions(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/rapi/view/episode/2375bf48-eceb-3861-a50c-33c5fde85ede"
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27_extended.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [
            {"name": "Jan Bureš", "capacity": "hlavní ekonom ČSOB"}
        ])
        self.assertEqual(episode["creditSource"],
                         "https://plus.rozhlas.cz/evropane-protestuji-proti-drahote-a-bydleni-ekonom-rostou-nerovnosti-nejen-v-9656044")
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21382352, False), (21382402, True),
                          (21382592, True), (21382619, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "excluded", None),
                          ("economic", "relevant", "csob-economic-insufficient-2026")])
        self.assertEqual(decisions[0]["source"], decisions[0]["scopeSource"])
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["csob-economic-insufficient-2026"]["score"],
                          assessments["csob-economic-insufficient-2026"]["status"]),
                         (None, "insufficient"))
        self.assertEqual((assessments["csob-cultural-2023"]["score"],
                          assessments["csob-cultural-2023"]["status"]),
                         (1, "scored"))

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "jan-bures")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "csob")
        self.assertIn("tři programově doložené reprízy", appearance["roleNote"])
        self.assertIn("nestačí ke skóre", appearance["economic"])
        self.assertIn("kulturní skóre ČSOB +1 se na ni nepoužije", appearance["cultural"])
        self.assertEqual(appearance["culturalEvidence"]["author"], "Václav Pešička")
        self.assertEqual(decisions[0]["author"], "Václav Pešička")
        self.assertIn("Oprávnění", profile["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual([(item["institution"], item["role"]) for item in affiliations
                          if item["guest"] == "jan-bures"], [("csob", "Hlavní ekonom")])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["csob"]["license"], "Public domain")
        self.assertTrue((ROOT / "site/public" / images["csob"]["image"].lstrip("/")).is_file())

    def test_stredula_applies_cmkos_economic_score_and_excludes_culture(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/pro-proti/prace-na-zivnost-nebo-zamestnani"
        broadcasts = json.loads(
            (source / "broadcasts" / "2026-10-29_2026-11-27.json").read_text())
        episode = next(item for item in broadcasts if item["source"] == recording)
        self.assertEqual(episode["guestCredits"], [
            {"name": "Josef Středula", "capacity": "předseda ČMKOS"},
            {"name": "Jaroslava Rezlerová",
             "capacity": "viceprezidentka Hospodářské komory ČR"},
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21322196, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording and
                            item["person"] == "Josef Středula"), key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "excluded", None),
                          ("economic", "relevant", "cmkos-economic-2026")])
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertEqual(decisions[0]["source"], decisions[0]["scopeSource"])
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "cmkos-economic-2026")
        self.assertEqual((assessment["organization"], assessment["score"],
                          assessment["decision"], assessment["since"]),
                         ("ČMKOS", 2, "approved", "2026-09-17"))
        self.assertTrue(assessment["publishable"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "josef-stredula")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "cmkos")
        self.assertIn("Jaroslava Rezlerová", appearance["roleNote"])
        self.assertIn("Lukáš Matoška", appearance["roleNote"])
        self.assertIn("ČMKOS +2", appearance["economic"])
        self.assertIn("mimo rozsah", appearance["cultural"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual([(item["institution"], item["role"]) for item in affiliations
                          if item["guest"] == "josef-stredula"], [("cmkos", "Předseda")])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["josef-stredula"]["license"], "CC BY-SA 4.0")
        self.assertEqual(images["cmkos"]["license"], "CC BY-SA 4.0")
        for key in ("josef-stredula", "cmkos"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_rezlerova_applies_chamber_score_and_exposes_missing_image_rights(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/pro-proti/prace-na-zivnost-nebo-zamestnani"
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = sorted((item for item in reviewed["appearances"]
                            if item["recording"] == recording and
                            item["person"] == "Jaroslava Rezlerová"),
                           key=lambda item: item["axis"])
        self.assertEqual([(item["axis"], item["status"], item["assessment"])
                          for item in decisions],
                         [("cultural", "excluded", None),
                          ("economic", "relevant", "hospodarska-komora-economic-2025")])
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertEqual(decisions[0]["source"], decisions[0]["scopeSource"])
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "hospodarska-komora-economic-2025")
        self.assertEqual((assessment["organization"], assessment["score"],
                          assessment["decision"], assessment["since"]),
                         ("Hospodářská komora ČR", -1, "approved", "2025-06-23"))
        self.assertTrue(assessment["publishable"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "jaroslava-rezlerova")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "hospodarska-komora-cr")
        self.assertIn("Josef Středula", appearance["roleNote"])
        self.assertIn("Lukáš Matoška", appearance["roleNote"])
        self.assertIn("tři reprízy", appearance["roleNote"])
        self.assertIn("Hospodářské komory −1", appearance["economic"])
        self.assertIn("mimo rozsah", appearance["cultural"])
        self.assertIn("Oprávnění", profile["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual([(item["institution"], item["role"]) for item in affiliations
                          if item["guest"] == "jaroslava-rezlerova"],
                         [("hospodarska-komora-cr", "Viceprezidentka")])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("jaroslava-rezlerova", images)
        self.assertNotIn("hospodarska-komora-cr", images)

    def test_september_alimony_debate_preserves_roles_repeats_and_axis_reviews(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "neplatici-alimentu-znovu-za-mrize-odstrasi-mini-neuplne-"
                     "rodiny-vezeni-nepomaha-zni-z")
        episode = json.loads((source / "broadcasts" / "2026-09-29.json").read_text())[0]
        self.assertEqual(episode["source"], recording)
        self.assertEqual(episode["guestCredits"], [
            {"name": "Iveta Novotná",
             "capacity": "ředitelka Asociace neúplných rodin"},
            {"name": "Jana Smiggels Kavková",
             "capacity": ("předsedkyně výboru Asociace organizací "
                          "v oblasti vězeňství")},
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21259195, False), (21259259, True), (21259279, True)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Iveta Novotná", "economic", "relevant",
             "asociace-neuplnych-rodin-economic-2026"),
            ("Iveta Novotná", "cultural", "relevant",
             "asociace-neuplnych-rodin-cultural-2026"),
            ("Jana Smiggels Kavková", "economic", "relevant",
             "aoov-economic-insufficient-2025"),
            ("Jana Smiggels Kavková", "cultural", "relevant",
             "aoov-cultural-2025"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})

        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["asociace-neuplnych-rodin-economic-2026"]["score"],
                          assessments["asociace-neuplnych-rodin-cultural-2026"]["score"],
                          assessments["aoov-cultural-2025"]["score"]), (1, -1, 2))
        self.assertEqual((assessments["aoov-economic-insufficient-2025"]["score"],
                          assessments["aoov-economic-insufficient-2025"]["status"]),
                         (None, "insufficient"))

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        novotna = next(item for item in profiles if item["id"] == "iveta-novotna")
        kavkova = next(item for item in profiles if item["id"] == "jana-smiggels-kavkova")
        self.assertIn("Lukáš Matoška", novotna["appearances"][0]["roleNote"])
        self.assertIn("dvě reprízy", kavkova["appearances"][0]["roleNote"])
        self.assertIn("licenci", novotna["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual({(item["guest"], item["institution"], item["role"])
                          for item in affiliations if item["guest"] in {
                              "iveta-novotna", "jana-smiggels-kavkova"}}, {
            ("iveta-novotna", "asociace-neuplnych-rodin", "Ředitelka"),
            ("jana-smiggels-kavkova",
             "asociace-organizaci-v-oblasti-vezenstvi", "Předsedkyně výboru"),
        })
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("iveta-novotna", "jana-smiggels-kavkova",
                    "asociace-neuplnych-rodin",
                    "asociace-organizaci-v-oblasti-vezenstvi"):
            self.assertNotIn(key, images)

        profile_source = (ROOT / "site/src/lib/profiles.ts").read_text()
        self.assertNotIn(".filter(a => a.exactSlotUnknown", profile_source)

    def test_september_ai_safety_repeat_excludes_both_axes_without_inventing_scores(self):
        source = ROOT / "data/research"
        recording = "https://www.mujrozhlas.cz/pro-proti/vyhubi-nas-umela-inteligence"
        episode = json.loads((source / "broadcasts" / "2026-09-28.json").read_text())[0]
        self.assertEqual((episode["date"], episode["source"]), ("2026-09-04", recording))
        self.assertEqual(episode["guestCredits"], [
            {"name": "Dalibor Kačmář",
             "capacity": ("ředitel pro technologie a bezpečnost české a slovenské "
                          "pobočky Microsoftu")},
            {"name": "Josef Holý",
             "capacity": "odborník na AI a spoluautor projektu Kanárci v síti"},
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256569, False), (21256599, True), (21256633, True),
            (21256653, True), (21259083, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Dalibor Kačmář", "economic", "excluded", None),
            ("Dalibor Kačmář", "cultural", "excluded", None),
            ("Josef Holý", "economic", "excluded", None),
            ("Josef Holý", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        for item in decisions:
            self.assertEqual(item["source"], item["scopeSource"])
            self.assertTrue(item["quote"].strip() and item["reason"].strip())
        holy = next(item for item in decisions if item["person"] == "Josef Holý")
        self.assertEqual((holy["capacity"], holy["organization"]), ("independent", None))

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        kacmar = next(item for item in profiles if item["id"] == "dalibor-kacmar")
        holy_profile = next(item for item in profiles if item["id"] == "josef-holy")
        self.assertEqual(kacmar["appearances"][0]["institution"],
                         "microsoft-cesko-a-slovensko")
        self.assertIsNone(holy_profile["appearances"][0]["institution"])
        self.assertIn("nepřenáší", holy_profile["appearances"][0]["roleNote"])
        self.assertIn("čtyři reprízy", kacmar["appearances"][0]["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual({(item["guest"], item["institution"], item["role"])
                          for item in affiliations if item["guest"] in {
                              "dalibor-kacmar", "josef-holy"}}, {
            ("dalibor-kacmar", "microsoft-cesko-a-slovensko",
             "Ředitel pro technologie a bezpečnost"),
            ("josef-holy", "kanarci-v-siti", "Spoluautor projektu"),
        })
        credits = json.loads((source / "text-edition-credits.json").read_text())
        edition = episode["creditSource"]
        self.assertEqual(credits[edition]["presenter"], "Lucie Vopálenská")

        images = json.loads((source / "profile-images.json").read_text())
        for key in ("dalibor-kacmar", "josef-holy", "microsoft-cesko-a-slovensko",
                    "kanarci-v-siti"):
            self.assertNotIn(key, images)

    def test_september_budget_repeat_remains_relevant_after_nrr_score_correction(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/reci-penez/"
                     "investicni-rozpocet-jedina-opravdova-investice-na-pristi-rok-jsou-"
                     "dukovany-varuje-ekonom")
        episode = json.loads((source / "broadcasts" / "2026-09-27.json").read_text())[0]
        self.assertEqual((episode["date"], episode["source"]), ("2026-09-24", recording))
        self.assertEqual(episode["organizations"], ["Národní rozpočtová rada"])
        self.assertEqual(episode["guestCredits"], [
            {"name": "Mojmír Hampl", "capacity": "předseda Národní rozpočtové rady"}
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21258686, False), (21258735, True), (21258924, True), (21258951, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        correction = json.loads((source / "text-batches" / "2026-12-06-narodni-rozpoctova-rada.json").read_text())
        key = "narodni-rozpoctova-rada-economic-2026"
        assessment = current_assessments(reviewed["assessments"] + correction["assessments"])[key]
        self.assertEqual((assessment["subject"], assessment["axis"], assessment["score"],
                          assessment["decision"], assessment["status"]),
                         ("narodni-rozpoctova-rada", "economic", None,
                          "approved", "insufficient"))
        history, = assessment["corrections"]
        self.assertEqual((history["from"]["score"], history["to"]["score"]), (1, None))
        revised = [dict(recording=item["edition"], **{key: value for key, value in item.items() if key != "edition"})
                   for item in correction["reviewedAppearances"] if item["edition"] == recording]
        decisions = [item for item, _ in current_appearances(
            [row for row in reviewed["appearances"] if row["recording"] == recording] + revised)]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "relevant", "narodni-rozpoctova-rada-economic-2026"),
            ("cultural", "excluded", None),
        })
        self.assertEqual({(item["capacity"], item["organization"])
                          for item in decisions}, {
            ("institution", "Národní rozpočtová rada"),
        })
        for item in decisions:
            self.assertNotIn("creditMethod", item)
            self.assertNotIn("participantCount", item)
        cultural = next(item for item in decisions if item["axis"] == "cultural")
        self.assertEqual(cultural["source"], cultural["scopeSource"])
        self.assertIn("čtyřech doložených vysíláních", cultural["reason"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "mojmir-hampl")
        self.assertEqual(profile["appearances"][0]["institution"],
                         "narodni-rozpoctova-rada")
        self.assertIn("nedostatek podkladů pro číselné skóre", profile["appearances"][0]["economic"])
        self.assertIn("tři reprízy", profile["appearances"][0]["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        affiliation = next(item for item in affiliations if item["guest"] == "mojmir-hampl")
        self.assertEqual((affiliation["institution"], affiliation["role"]),
                         ("narodni-rozpoctova-rada", "Předseda"))
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Václav Pešička")

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["mojmir-hampl"]["license"], "CC BY-SA 4.0")
        self.assertEqual(images["narodni-rozpoctova-rada"]["license"],
                         "Oficiální mediální podklad NRR")
        for key in ("mojmir-hampl", "narodni-rozpoctova-rada"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_milk_prices_repeat_applies_socr_score_and_excludes_cultural_axis(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/dvacet-minut-radiozurnalu/"
                     "obchodni-retezce-ceny-mleka-dotuji-rada-mlekaru-nevyuzila-"
                     "supertucne")
        episode = json.loads((source / "broadcasts" / "2026-09-26.json").read_text())[0]
        self.assertEqual((episode["date"], episode["source"]), ("2026-09-25", recording))
        self.assertEqual(episode["organizations"],
                         ["Svaz obchodu a cestovního ruchu ČR"])
        self.assertEqual(episode["guestCredits"], [
            {"name": "Tomáš Prouza",
             "capacity": "prezident Svazu obchodu a cestovního ruchu ČR"}
        ])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21258832, True), (21258859, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] ==
                          "svaz-obchodu-a-cestovniho-ruchu-cr-economic-2026")
        self.assertEqual((assessment["subject"], assessment["axis"],
                          assessment["score"], assessment["decision"],
                          assessment["status"]),
                         ("svaz-obchodu-a-cestovniho-ruchu-cr", "economic", -1,
                          "approved", "scored"))
        self.assertIn("snížení DPH", assessment["evidence"]["quote"])
        self.assertIn("není −2", assessment["counterevidence"])
        self.assertEqual(assessment["evidenceHash"],
                         "17477c83036783139cc28ec3d79d18d82376258f1accb69acddeef3c4c6d299b")

        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "relevant",
             "svaz-obchodu-a-cestovniho-ruchu-cr-economic-2026"),
            ("cultural", "excluded", None),
        })
        self.assertEqual({(item["capacity"], item["organization"])
                          for item in decisions}, {
            ("institution", "Svaz obchodu a cestovního ruchu ČR"),
        })
        for item in decisions:
            self.assertNotIn("creditMethod", item)
            self.assertNotIn("participantCount", item)
        cultural = next(item for item in decisions if item["axis"] == "cultural")
        self.assertEqual(cultural["source"], cultural["scopeSource"])
        self.assertIn("obou doložených vysíláních", cultural["reason"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "tomas-prouza")
        self.assertEqual(profile["appearances"][0]["institution"],
                         "svaz-obchodu-a-cestovniho-ruchu-cr")
        self.assertIn("nikoli Prouzovo osobní skóre",
                      profile["appearances"][0]["economic"])
        self.assertIn("obě označuje jako reprízu",
                      profile["appearances"][0]["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        affiliation = next(item for item in affiliations if item["guest"] ==
                           "tomas-prouza")
        self.assertEqual((affiliation["institution"], affiliation["role"]),
                         ("svaz-obchodu-a-cestovniho-ruchu-cr", "Prezident"))
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Tomáš Pancíř")

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["tomas-prouza"]["license"], "CC BY-SA 3.0")
        self.assertEqual(images["svaz-obchodu-a-cestovniho-ruchu-cr"]["license"],
                         "Oficiální mediální podklad SOCR ČR")
        for key in ("tomas-prouza", "svaz-obchodu-a-cestovniho-ruchu-cr"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_budget_interview_applies_motoriste_score_and_excludes_cultural_axis(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/dvacet-minut-radiozurnalu/"
                     "rozpocet-je-sestaven-zodpovedne-v-pristim-roce-snizime-"
                     "schodek-o-dalsich")
        episode = json.loads((source / "broadcasts" / "2026-09-23.json").read_text())[0]
        self.assertEqual((episode["date"], episode["source"]),
                         ("2026-09-22", recording))
        self.assertEqual(episode["organizations"], ["Motoristé sobě"])
        self.assertEqual(episode["guestCredits"], [{
            "name": "Boris Šťastný",
            "capacity": ("ministr pro sport, prevenci a zdraví, předseda "
                         "poslaneckého klubu Motoristů sobě"),
        }])
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21258498, False), (21258525, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "relevant", "motoriste-sobe-economic-2025"),
            ("cultural", "excluded", None),
        })
        self.assertEqual({(item["capacity"], item["organization"])
                          for item in decisions}, {
            ("politician", "Motoristé sobě"),
        })
        for item in decisions:
            self.assertNotIn("creditMethod", item)
            self.assertNotIn("participantCount", item)
        cultural = next(item for item in decisions if item["axis"] == "cultural")
        self.assertEqual(cultural["source"], cultural["scopeSource"])
        self.assertIn("premiéře a repríze", cultural["reason"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "boris-stastny")
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "motoriste-sobe")
        self.assertIn("nikoli osobní skóre Borise Šťastného",
                      appearance["economic"])
        self.assertIn("jednu premiéru a jednu reprízu", appearance["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        affiliation = next(item for item in affiliations
                           if item["guest"] == "boris-stastny")
        self.assertEqual(affiliation["institution"], "motoriste-sobe")
        self.assertIn("Předseda poslaneckého klubu".lower(),
                      affiliation["role"].lower())
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Tomáš Pancíř")

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["boris-stastny"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["boris-stastny"]["image"].lstrip("/")).is_file())

    def test_belohradsky_personal_review_keeps_economic_axis_unscored(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/osobnost-plus/"
                     "belohradsky-vznikne-novy-svetovy-rad-ted-se-mluvi-o-"
                     "valce-ale-o-vse-bojovat-je-prilis")
        episodes = json.loads((source / "broadcasts" / "2026-09-23.json").read_text())
        episode = next(item for item in episodes if item["source"] == recording)
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-23", []))
        self.assertEqual(episode["guestCredits"], [{
            "name": "Václav Bělohradský",
            "capacity": "filozof a sociolog",
        }])
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21258572, False), (21258612, True), (21258641, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "vaclav-belohradsky-economic-insufficient-2026")
        self.assertEqual((assessment["subject"], assessment["organization"],
                          assessment["status"], assessment["score"]),
                         ("vaclav-belohradsky", None, "insufficient", None))
        self.assertTrue(assessment["publishable"])
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "relevant", assessment["id"]),
            ("cultural", "excluded", None),
        })
        economic = next(item for item in decisions if item["axis"] == "economic")
        self.assertEqual((economic["subject"], economic["capacity"],
                          economic["organization"]),
                         ("vaclav-belohradsky", "independent", None))
        cultural = next(item for item in decisions if item["axis"] == "cultural")
        self.assertEqual(cultural["source"], cultural["scopeSource"])
        self.assertIn("všechna tři doložená vysílání", cultural["reason"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        profile = next(item for item in profiles if item["id"] == "vaclav-belohradsky")
        appearance = profile["appearances"][0]
        self.assertIsNone(appearance["institution"])
        self.assertIn("nedostatek podkladů bez skóre", appearance["economic"])
        self.assertIn("jednu premiéru a dvě reprízy", appearance["roleNote"])
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Barbora Tachecí")

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["vaclav-belohradsky"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["vaclav-belohradsky"]["image"].lstrip("/")).is_file())

        audit = {
            "minutes": 10,
            "approved": {axis: {} for axis in ("economic", "cultural")},
        }
        summary = {"axes": {axis: {"time": {}}
                            for axis in ("economic", "cultural")}}
        reviewed_window(source, audit, [episode], [{
            "recording": recording,
            "slotId": 21258572,
            "externalGuests": 1,
            "minutes": 10,
        }], summary, True)
        applied = next(item for item in audit["decisions"]
                       if item["person"] == "Václav Bělohradský"
                       and item["axis"] == "economic")
        self.assertEqual(applied["slots"], [21258572])
        self.assertEqual(summary["axes"]["economic"]["time"]["missing"],
                         {"insufficient": 600})
        self.assertEqual(summary["axes"]["cultural"]["time"]["excluded"], 600)

    def test_august_personal_score_overrides_politicians_party_for_the_appearance(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/interview-plus/"
                     "niedermayer-ruseni-eurocenter-zapada-do-kulturnich-valek-"
                     "kopani-do-bruselu-zachazi")
        episodes = json.loads((source / "broadcasts" / "2026-08-20.json").read_text())
        episode = next(item for item in episodes if item["source"] == recording)
        decisions = [item for item in json.loads(
            (source / "reviewed-contributions.json").read_text())["appearances"]
            if item["recording"] == recording]
        economic = next(item for item in decisions if item["axis"] == "economic")
        self.assertEqual((economic["capacity"], economic["organization"],
                          economic["assessment"]),
                         ("politician", "TOP 09",
                          "ludek-niedermayer-economic-2026-08"))

        audit = {
            "minutes": 10,
            "approved": {axis: {} for axis in ("economic", "cultural")},
        }
        summary = {"axes": {axis: {"time": {}}
                            for axis in ("economic", "cultural")}}
        reviewed_window(source, audit, [episode], [{
            "recording": recording,
            "slotId": 21199907,
            "externalGuests": 1,
            "minutes": 10,
        }], summary, True)
        self.assertEqual(summary["axes"]["economic"]["time"]["bins"][1], 600)
        self.assertEqual(summary["axes"]["cultural"]["time"]["excluded"], 600)

    def test_september_fuel_prices_debate_applies_party_scores_and_excludes_cultural_axis(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "zkroti-vlada-ceny-benzinu-ted-je-jine-nez-na-jare-zni-z-"
                     "ano-ods-regulace-prosperitu")
        episodes = json.loads((source / "broadcasts" / "2026-09-21.json").read_text())
        episode = next(item for item in episodes if item["source"] == recording)
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-21", ["ODS", "ANO"]))
        self.assertEqual({(item["name"], item["capacity"])
                          for item in episode["guestCredits"]}, {
            ("Ivan Adamec", "místopředseda sněmovního hospodářského výboru za ODS"),
            ("Roman Kubíček", "člen sněmovního hospodářského výboru za ANO"),
        })
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21258343, False), (21258407, True), (21258427, True),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Ivan Adamec", "economic", "relevant", "ods-economic-2026"),
            ("Ivan Adamec", "cultural", "excluded", None),
            ("Roman Kubíček", "economic", "relevant", "ano-economic-2025"),
            ("Roman Kubíček", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        for item in decisions:
            self.assertEqual((item["capacity"], item["organization"]),
                             ("politician", "ODS" if item["person"] == "Ivan Adamec"
                              else "ANO"))
            if item["axis"] == "cultural":
                self.assertEqual(item["source"], item["scopeSource"])
                self.assertIn("všech třech doložených vysíláních", item["reason"])

        profiles = json.loads((source / "public-guest-profiles.json").read_text())
        appearances = {item["id"]: item["appearances"][0] for item in profiles
                       if item["id"] in {"ivan-adamec", "roman-kubicek"}}
        self.assertEqual({key: value["institution"] for key, value in appearances.items()},
                         {"ivan-adamec": "ods", "roman-kubicek": "ano"})
        self.assertIn("nikoli osobní skóre Ivana Adamce",
                      appearances["ivan-adamec"]["economic"])
        self.assertIn("nikoli osobní skóre Romana Kubíčka",
                      appearances["roman-kubicek"]["economic"])
        self.assertTrue(all("jednu premiéru a dvě reprízy" in item["roleNote"]
                            for item in appearances.values()))

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual({(item["guest"], item["institution"])
                          for item in affiliations if item["guest"] in appearances}, {
            ("ivan-adamec", "ods"), ("roman-kubicek", "ano"),
        })
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual((images["ivan-adamec"]["license"],
                          images["roman-kubicek"]["license"]),
                         ("CC BY 2.0", "CC BY-SA 4.0"))
        for key in appearances:
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

        audit = {
            "minutes": 20,
            "approved": {axis: {} for axis in ("economic", "cultural")},
        }
        summary = {"axes": {axis: {"time": {}}
                            for axis in ("economic", "cultural")}}
        reviewed_window(source, audit, [episode], [{
            "recording": recording,
            "slotId": 21258343,
            "externalGuests": 2,
            "minutes": 20,
        }], summary, True)
        self.assertEqual(summary["axes"]["economic"]["time"]["bins"][-1], 1200)
        self.assertEqual(sum(summary["axes"]["economic"]["time"]["bins"].values()),
                         1200)
        self.assertEqual(summary["axes"]["economic"]["time"]["coverage"], 1)
        self.assertEqual(summary["axes"]["cultural"]["time"]["excluded"], 1200)

    def test_september_fischer_and_osinga_profiles_publish_insufficient_and_excluded_axes(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-09-21.json").read_text())
        expected = {
            "Petr Fischer": {
                "recording": ("https://www.mujrozhlas.cz/osobnost-plus/"
                              "stredova-politika-uz-neoslovuje-lide-hledaji-komu-dat-"
                              "sanci-rika-fischer-o-volbach-v"),
                "subject": "petr-fischer",
                "assessment": "petr-fischer-economic-insufficient-2026",
                "slots": [(21258349, False), (21258389, True), (21258419, True)],
                "presenter": "Barbora Tachecí",
            },
            "Frans Osinga": {
                "recording": ("https://www.mujrozhlas.cz/interview-plus/"
                              "jsme-v-ere-jakou-jsme-od-roku-1945-nezazili-k-miru-je-"
                              "treba-rusko-donutit-rika"),
                "subject": "frans-osinga",
                "assessment": "frans-osinga-economic-insufficient-2026",
                "slots": [(21258355, False), (21258379, True), (21258431, True)],
                "presenter": "Viktor Daněk",
            },
        }
        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        images = json.loads((source / "profile-images.json").read_text())
        credits = json.loads((source / "text-edition-credits.json").read_text())

        for person, item in expected.items():
            episode = next(ep for ep in episodes if ep["source"] == item["recording"])
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                             item["slots"])
            self.assertEqual(episode["organizations"], [])
            decisions = [claim for claim in reviewed["appearances"]
                         if claim["recording"] == item["recording"]]
            self.assertEqual({(claim["axis"], claim["status"], claim["assessment"])
                              for claim in decisions}, {
                ("economic", "relevant", item["assessment"]),
                ("cultural", "excluded", None),
            })
            self.assertTrue(all(claim["capacity"] == "independent" and
                                claim["organization"] is None for claim in decisions))
            self.assertEqual((assessments[item["assessment"]]["subject"],
                              assessments[item["assessment"]]["status"],
                              assessments[item["assessment"]]["score"]),
                             (item["subject"], "insufficient", None))
            appearance = profiles[item["subject"]]["appearances"][0]
            self.assertIn("jednu premiéru a dvě reprízy", appearance["roleNote"])
            self.assertIn("nedostatek podkladů bez skóre", appearance["economic"])
            self.assertEqual(credits[episode["creditSource"]]["presenter"],
                             item["presenter"])
            self.assertTrue((ROOT / "site/public" /
                             images[item["subject"]]["image"].lstrip("/")).is_file())

            audit = {
                "minutes": 10,
                "approved": {axis: {} for axis in ("economic", "cultural")},
            }
            summary = {"axes": {axis: {"time": {}}
                                for axis in ("economic", "cultural")}}
            reviewed_window(source, audit, [episode], [{
                "recording": item["recording"],
                "slotId": item["slots"][0][0],
                "externalGuests": 1,
                "minutes": 10,
            }], summary, True)
            self.assertEqual(summary["axes"]["economic"]["time"]["missing"],
                             {"insufficient": 600})
            self.assertEqual(summary["axes"]["cultural"]["time"]["excluded"], 600)

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        osinga = next(item for item in affiliations if item["guest"] == "frans-osinga")
        self.assertEqual(osinga["institution"], "leiden-university")
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertEqual({item["axis"] for item in
                          institutions["leiden-university"]["axisNotes"]},
                         {"economic", "cultural"})
        self.assertEqual(images["leiden-university"]["license"], "CC BY-SA 3.0")
        self.assertTrue((ROOT / "site/public" /
                         images["leiden-university"]["image"].lstrip("/")).is_file())

    def test_september_torak_profile_keeps_affiliation_separate_from_personal_score(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/leonardo-plus/"
                     "i-me-meli-dat-rodice-do-zvlastni-skoly-protoze-jsem-rom-"
                     "rika-petr-torak-pomaha-romum")
        episodes = json.loads((source / "broadcasts" / "2026-09-20.json").read_text())
        episode = next(item for item in episodes if item["source"] == recording)
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-20", []))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21258247, False), (21258289, True)])
        self.assertEqual([(item["name"], item["capacity"])
                          for item in episode["guestCredits"]], [
            ("Petr Torák",
             "český honorární konzul a ředitel britské nevládní organizace COMPAS"),
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "excluded", None),
            ("cultural", "relevant", "petr-torak-cultural-2026"),
        })
        self.assertTrue(all(item["capacity"] == "independent" and
                            item["organization"] is None for item in decisions))
        self.assertEqual((assessments["petr-torak-cultural-2026"]["subject"],
                          assessments["petr-torak-cultural-2026"]["status"],
                          assessments["petr-torak-cultural-2026"]["score"]),
                         ("petr-torak", "scored", 1))
        self.assertEqual((assessments["compas-charity-economic-insufficient-2024"]
                          ["status"],
                          assessments["compas-charity-economic-insufficient-2024"]
                          ["score"]), ("insufficient", None))
        self.assertEqual((assessments["compas-charity-cultural-2024"]["status"],
                          assessments["compas-charity-cultural-2024"]["score"]),
                         ("scored", 2))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        appearance = profiles["petr-torak"]["appearances"][0]
        self.assertEqual(appearance["institution"], "compas-charity")
        self.assertIn("jednu premiéru a jednu reprízu", appearance["roleNote"])
        self.assertIn("institucionální skóre na účast nepřenáší",
                      appearance["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        affiliation = next(item for item in affiliations
                           if item["guest"] == "petr-torak")
        self.assertEqual(affiliation["institution"], "compas-charity")
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        compas = institutions["compas-charity"]
        self.assertEqual({item["axis"] for item in compas["axisNotes"]},
                         {"economic", "cultural"})
        self.assertIn("Logo se nezveřejňuje", compas["finding"])
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Martina Mašková")
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["petr-torak"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["petr-torak"]["image"].lstrip("/")).is_file())

        audit = {
            "minutes": 10,
            "approved": {axis: {} for axis in ("economic", "cultural")},
        }
        summary = {"axes": {axis: {"time": {}}
                            for axis in ("economic", "cultural")}}
        reviewed_window(source, audit, [episode], [{
            "recording": recording,
            "slotId": 21258247,
            "externalGuests": 1,
            "minutes": 10,
        }], summary, True)
        self.assertEqual(summary["axes"]["economic"]["time"]["excluded"], 600)
        self.assertEqual(summary["axes"]["cultural"]["time"]["bins"][1], 600)
        self.assertEqual(summary["axes"]["cultural"]["time"]["coverage"], 1)

    def test_september_budget_panel_scores_two_personal_positions_and_keeps_uncertainty(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/chyba-systemu/"
                     "bittner-ridime-stat-jako-jzd-hlavne-jadro-zbrane-dalnice-"
                     "stat-ma-ale-pecovat-o")
        episode = json.loads((source / "broadcasts" / "2026-09-19.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-19", []))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21258161, False), (21258268, True)])
        self.assertEqual([item["name"] for item in episode["guestCredits"]], [
            "Apolena Rychlíková", "David Klimeš", "Jan Bittner",
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual(len(decisions), 6)
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Apolena Rychlíková", "economic", "relevant",
             "apolena-rychlikova-economic-2026"),
            ("Apolena Rychlíková", "cultural", "excluded", None),
            ("David Klimeš", "economic", "relevant",
             "david-klimes-economic-insufficient-2026"),
            ("David Klimeš", "cultural", "excluded", None),
            ("Jan Bittner", "economic", "relevant", "jan-bittner-economic-2026"),
            ("Jan Bittner", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 3)})
        self.assertTrue(all(item["capacity"] == "independent" and
                            item["organization"] is None for item in decisions))
        self.assertEqual((assessments["apolena-rychlikova-economic-2026"]["status"],
                          assessments["apolena-rychlikova-economic-2026"]["score"]),
                         ("scored", 1))
        self.assertEqual((assessments["jan-bittner-economic-2026"]["status"],
                          assessments["jan-bittner-economic-2026"]["score"]),
                         ("scored", 1))
        self.assertEqual((assessments["david-klimes-economic-insufficient-2026"]
                          ["status"],
                          assessments["david-klimes-economic-insufficient-2026"]
                          ["score"]), ("insufficient", None))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for key in ("apolena-rychlikova", "david-klimes", "jan-bittner"):
            appearance = next(item for item in profiles[key]["appearances"]
                              if item.get("archiveUrl") == recording)
            self.assertIn("institucion", appearance["roleNote"])
        self.assertIn("doloženou licencí", profiles["jan-bittner"]["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertEqual({(item["guest"], item["institution"])
                          for item in affiliations if item["guest"] in {
                              "apolena-rychlikova", "david-klimes", "jan-bittner"}}, {
            ("apolena-rychlikova", "page-not-found"),
            ("david-klimes", "univerzita-karlova"),
            ("jan-bittner", "vysoka-skola-ekonomicka-v-praze"),
        })
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        page_not_found = institutions["page-not-found"]
        self.assertEqual({item["axis"] for item in page_not_found["axisNotes"]},
                         {"economic", "cultural"})
        self.assertIn("Logo se nezveřejňuje", page_not_found["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Jan Pokorný")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Jan Pokorný", "ert"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["apolena-rychlikova"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["apolena-rychlikova"]["image"].lstrip("/")).is_file())
        self.assertNotIn("jan-bittner", images)

        audit = {
            "minutes": 30,
            "approved": {axis: {} for axis in ("economic", "cultural")},
        }
        summary = {"axes": {axis: {"time": {}}
                            for axis in ("economic", "cultural")}}
        reviewed_window(source, audit, [episode], [{
            "recording": recording,
            "slotId": 21258161,
            "externalGuests": 3,
            "minutes": 30,
        }], summary, True)
        self.assertEqual(summary["axes"]["economic"]["time"]["bins"][1], 1200)
        self.assertEqual(summary["axes"]["economic"]["time"]["missing"],
                         {"insufficient": 600})
        self.assertAlmostEqual(float(summary["axes"]["economic"]["time"]["coverage"]),
                               2 / 3)
        self.assertEqual(summary["axes"]["cultural"]["time"]["excluded"], 1800)

    def test_september_afd_debate_scores_personal_middle_positions(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "vetsinu-kriterii-pro-zakaz-afd-splnuje-rika-nurnberger-"
                     "schuster-tak-silnou-stranu-zakazat")
        episode = json.loads((source / "broadcasts" / "2026-09-18.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-18", []))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21258049, False), (21258079, True), (21258113, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]], [
            "Jörg Nürnberger", "Robert Schuster",
        ])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Jörg Nürnberger", "economic", "excluded", None),
            ("Jörg Nürnberger", "cultural", "relevant",
             "jorg-nurnberger-cultural-2026"),
            ("Robert Schuster", "economic", "excluded", None),
            ("Robert Schuster", "cultural", "relevant",
             "robert-schuster-cultural-2026"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item["capacity"] == "independent" and
                            item["organization"] is None for item in decisions))
        for assessment_id in ("jorg-nurnberger-cultural-2026",
                              "robert-schuster-cultural-2026"):
            assessment = assessments[assessment_id]
            self.assertEqual((assessment["status"], assessment["score"],
                              assessment["decision"], assessment["publishable"]),
                             ("scored", 0, "approved", True))
            self.assertIn("ústav", assessment["counterevidence"].lower())
        self.assertEqual(assessments["jorg-nurnberger-cultural-2026"]
                         ["evidenceHash"],
                         "06249d7d9a136669c3ea169cb33e8c6bbcb6e91f75fdece84e402148d9a5e1eb")
        self.assertEqual(assessments["robert-schuster-cultural-2026"]
                         ["evidenceHash"],
                         "0a68da4b7de0f4aa00e7d3b327242a6e3aadcd59602cdb2dfef4c15c156ebc28")

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for key in ("jorg-nurnberger", "robert-schuster"):
            appearance = next(item for item in profiles[key]["appearances"]
                              if item.get("archiveUrl") == recording)
            self.assertIn("nikoli", appearance["roleNote"])
        self.assertIn("oprávnění", profiles["robert-schuster"]["portraitNote"]["text"])

        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertEqual({item["axis"] for item in
                          institutions["spd-deutschland"]["axisNotes"]},
                         {"economic", "cultural"})
        self.assertEqual({item["axis"] for item in
                          institutions["pravo"]["axisNotes"]},
                         {"economic", "cultural"})
        self.assertIn("Logo se nezveřejňuje", institutions["pravo"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lucie Vopálenská")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lucie Vopálenská", "aha"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["jorg-nurnberger"]["license"], "CC BY 4.0")
        self.assertEqual(images["spd-deutschland"]["license"], "Public domain")
        for key in ("jorg-nurnberger", "spd-deutschland"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_inclusion_debate_scores_economic_and_excludes_cultural(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/rapi/view/episode/"
                     "b37f6aa0-dc81-3251-bc83-4dc56c43802a")
        episode = json.loads((source / "broadcasts" / "2026-09-16.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-16", ["Piráti", "Motoristé sobě"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257826, False), (21257856, True), (21257889, True),
            (21257909, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Andrea Hoffmannová", "Miroslav Krejčí"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Andrea Hoffmannová", "economic", "relevant",
             "andrea-hoffmannova-economic-2026"),
            ("Andrea Hoffmannová", "cultural", "excluded", None),
            ("Miroslav Krejčí", "economic", "relevant",
             "motoriste-sobe-economic-2025"),
            ("Miroslav Krejčí", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        andrea = assessments["andrea-hoffmannova-economic-2026"]
        self.assertEqual((andrea["subject"], andrea["organization"],
                          andrea["score"], andrea["status"]),
                         ("andrea-hoffmannova", "Piráti", 1, "scored"))
        self.assertEqual(andrea["evidenceHash"],
                         "07c7de49e0b62624bfe1c834b55033227db7963e6c34a3f7dc27b22d792f327f")

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        self.assertEqual(profiles["andrea-hoffmannova"]["appearances"][0]["institution"],
                         "pirati")
        krejci = next(item for item in profiles["miroslav-krejci"]["appearances"]
                      if item.get("archiveUrl") == recording)
        self.assertEqual(krejci["institution"], "motoriste-sobe")
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertIn(("andrea-hoffmannova", "pirati"),
                      {(item["guest"], item["institution"]) for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "dci"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["andrea-hoffmannova"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["andrea-hoffmannova"]["image"].lstrip("/")).is_file())

    def test_september_child_certificate_debate_scores_cultural_and_excludes_economic(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "se-da-pozadat-o-prezkum-detskeho-certifikatu-navrhuje-haas-"
                     "mala-nedokazu-si-predstavit")
        episode = json.loads((source / "broadcasts" / "2026-09-15.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-15", ["ODS", "ANO"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257715, False), (21257779, True), (21257799, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Karel Haas", "Taťána Malá"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Karel Haas", "economic", "excluded", None),
            ("Karel Haas", "cultural", "relevant", "karel-haas-cultural-2026"),
            ("Taťána Malá", "economic", "excluded", None),
            ("Taťána Malá", "cultural", "relevant", "tatana-mala-cultural-2026"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["karel-haas-cultural-2026"]["subject"],
                          assessments["karel-haas-cultural-2026"]["organization"],
                          assessments["karel-haas-cultural-2026"]["score"]),
                         ("karel-haas", "ODS", 1))
        self.assertEqual((assessments["tatana-mala-cultural-2026"]["subject"],
                          assessments["tatana-mala-cultural-2026"]["organization"],
                          assessments["tatana-mala-cultural-2026"]["score"]),
                         ("tatana-mala", "ANO", -1))
        self.assertEqual(assessments["karel-haas-cultural-2026"]["evidenceHash"],
                         "9310466ae697a430a356fdcdc33ef979c05a970b46e69901f2ae7a5d5adcbe20")
        self.assertEqual(assessments["tatana-mala-cultural-2026"]["evidenceHash"],
                         "70b9082dda996e965415f0043387af57416786954ddfa690c1631da4dde2a762")

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for key in ("karel-haas", "tatana-mala"):
            appearance = next(item for item in profiles[key]["appearances"]
                              if item.get("archiveUrl") == recording)
            self.assertIn("osobní skóre", appearance["cultural"])
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("karel-haas", "ods"), ("tatana-mala", "ano")} <=
                        {(item["guest"], item["institution"]) for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "kma"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["karel-haas"]["license"], "CC BY-SA 4.0")
        self.assertEqual(images["tatana-mala"]["license"], "CC BY-SA 4.0")

    def test_september_unemployment_support_debate_scores_people_and_excludes_cultural(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "mela-se-snizit-podpora-v-nezamestnanosti")
        episode = json.loads((source / "broadcasts" / "2026-09-14.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-14", ["Institut liberálních studií",
                                         "Člověk v tísni"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257603, False), (21257667, True), (21257687, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Martin Pánek", "Daniel Hůle"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Martin Pánek", "economic", "relevant", "martin-panek-economic-2026"),
            ("Martin Pánek", "cultural", "excluded", None),
            ("Daniel Hůle", "economic", "relevant", "daniel-hule-economic-2026"),
            ("Daniel Hůle", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["martin-panek-economic-2026"]["subject"],
                          assessments["martin-panek-economic-2026"]["score"],
                          assessments["martin-panek-economic-2026"]["status"]),
                         ("martin-panek", -1, "scored"))
        self.assertEqual((assessments["daniel-hule-economic-2026"]["subject"],
                          assessments["daniel-hule-economic-2026"]["score"],
                          assessments["daniel-hule-economic-2026"]["status"]),
                         ("daniel-hule", 1, "scored"))
        self.assertEqual(assessments["martin-panek-economic-2026"]["evidenceHash"],
                         "53500a83fa70a7b488ee3299c7bcf7407a7a0db08acae0f26f900c5485f90e35")
        self.assertEqual(assessments["daniel-hule-economic-2026"]["evidenceHash"],
                         "2c77d2dbce0f829ec552b92ad1f5dc1743a89773738b69b67797df634ef98672")

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        self.assertEqual(profiles["martin-panek"]["appearances"][0]["institution"],
                         "institut-liberalnich-studii")
        self.assertEqual(profiles["daniel-hule"]["appearances"][0]["institution"],
                         "clovek-v-tisni")
        self.assertIn("nepřebíráme", profiles["daniel-hule"]["portraitNote"]["text"])
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("martin-panek", "institut-liberalnich-studii"),
                         ("daniel-hule", "clovek-v-tisni")} <=
                        {(item["guest"], item["institution"]) for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "esta"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["martin-panek"]["license"], "CC BY-SA 4.0")
        self.assertEqual(images["institut-liberalnich-studii"]["license"],
                         "CC BY-SA 4.0")
        self.assertEqual(images["clovek-v-tisni"]["license"], "Public domain")
        for key in ("martin-panek", "institut-liberalnich-studii", "clovek-v-tisni"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_building_law_debate_is_excluded_from_both_axes(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "stavebni-novela-je-prinos-ale-siri-se-kolem-ni-myty-"
                     "rika-zmocnenkyne-pravnicka-kritika-ma")
        episode = json.loads((source / "broadcasts" / "2026-09-10.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-10", ["Ministerstvo pro místní rozvoj",
                                         "Právnická fakulta Univerzity Karlovy"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257197, False), (21257227, True), (21257261, True),
            (21257281, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Hana Landová", "Martina Franková"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Hana Landová", "economic", "excluded", None),
            ("Hana Landová", "cultural", "excluded", None),
            ("Martina Franková", "economic", "excluded", None),
            ("Martina Franková", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for key, institution in (("hana-landova", "ministerstvo-pro-mistni-rozvoj"),
                                 ("martina-frankova", "pravnicka-fakulta-uk")):
            self.assertEqual(profiles[key]["appearances"][0]["institution"], institution)
            self.assertIn("nepřebíráme", profiles[key]["portraitNote"]["text"])
            self.assertIn("mimo ekonomickou osu",
                          profiles[key]["appearances"][0]["economic"])
            self.assertIn("mimo kulturní osu",
                          profiles[key]["appearances"][0]["cultural"])

        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("ministerstvo-pro-mistni-rozvoj", institutions)
        self.assertIn("pravnicka-fakulta-uk", institutions)
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("hana-landova", "ministerstvo-pro-mistni-rozvoj"),
                         ("martina-frankova", "pravnicka-fakulta-uk")} <=
                        {(item["guest"], item["institution"])
                         for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "esta"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["pravnicka-fakulta-uk"]["license"], "CC BY-SA 4.0")
        self.assertEqual(images["ministerstvo-pro-mistni-rozvoj"]["license"],
                         "Official logo – external-use rules")
        for key in ("pravnicka-fakulta-uk", "ministerstvo-pro-mistni-rozvoj"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_serbia_debate_excludes_both_axes_and_publishes_affiliation_conflict(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "pohreb-mladice-mela-evropa-vic-odsoudit-mini-kolar-"
                     "stanek-meli-bychom-tu-zemi-trochu")
        episode = json.loads((source / "broadcasts" / "2026-09-09.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-09", ["Motoristé sobě", "TOP 09"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257086, False), (21257116, True), (21257149, True),
            (21257169, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Antonín Staněk", "Ondřej Kolář"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Antonín Staněk", "economic", "excluded", None),
            ("Antonín Staněk", "cultural", "excluded", None),
            ("Ondřej Kolář", "economic", "excluded", None),
            ("Ondřej Kolář", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        stanek = profiles["antonin-stanek"]["appearances"][0]
        kolar = profiles["ondrej-kolar"]["appearances"][0]
        self.assertEqual(stanek["institution"], "motoriste-sobe")
        self.assertIn("Přísahu", stanek["roleNote"])
        self.assertIn("žádné stranické skóre", stanek["roleNote"])
        self.assertEqual(kolar["institution"], "top-09")
        self.assertIn("stranické skóre nepoužije", kolar["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertNotIn("antonin-stanek", {item["guest"] for item in affiliations})
        self.assertIn(("ondrej-kolar", "top-09"),
                      {(item["guest"], item["institution"])
                       for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lucie Vopálenská")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lucie Vopálenská", "aha"])
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("antonin-stanek", "ondrej-kolar"):
            self.assertEqual(images[key]["license"], "CC BY-SA 4.0")
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_civil_service_debate_excludes_both_axes_and_publishes_guests(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "cistky-ci-kvalitnejsi-urady-hrozi-rychlejsi-"
                     "vyhazovani-rika-jurecka-ozanova-pojistky")
        episode = json.loads((source / "broadcasts" / "2026-09-07.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-07", ["ANO", "KDU-ČSL"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256863, False), (21256927, True), (21256947, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Zuzana Ožanová", "Marian Jurečka"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Zuzana Ožanová", "economic", "excluded", None),
            ("Zuzana Ožanová", "cultural", "excluded", None),
            ("Marian Jurečka", "economic", "excluded", None),
            ("Marian Jurečka", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        ozanova = profiles["zuzana-ozanova"]
        jurecka = profiles["marian-jurecka"]
        self.assertEqual(ozanova["appearances"][0]["institution"], "ano")
        self.assertIn("licenci", ozanova["portraitNote"]["text"])
        self.assertEqual(jurecka["appearances"][0]["institution"], "kdu-csl")
        self.assertIn("dvě reprízy", jurecka["appearances"][0]["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("zuzana-ozanova", "ano"),
                         ("marian-jurecka", "kdu-csl")} <=
                        {(item["guest"], item["institution"])
                         for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "aha"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["marian-jurecka"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["marian-jurecka"]["image"].lstrip("/")).is_file())

    def test_september_afd_debate_keeps_cultural_uncertainty_and_excludes_economic(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "doksansky-nemci-volili-afd-kvuli-strachu-z-migrace-"
                     "lipavsky-pro-radikaly-je-ale-i-cech")
        episode = json.loads((source / "broadcasts" / "2026-09-08.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-08", ["ANO", "ODS"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256975, False), (21257039, True), (21257059, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Denis Doksanský", "Jan Lipavský"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Denis Doksanský", "economic", "excluded", None),
            ("Denis Doksanský", "cultural", "relevant",
             "denis-doksansky-cultural-insufficient-2026"),
            ("Jan Lipavský", "economic", "excluded", None),
            ("Jan Lipavský", "cultural", "relevant",
             "jan-lipavsky-cultural-insufficient-2026"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        for key in ("denis-doksansky-cultural-insufficient-2026",
                    "jan-lipavsky-cultural-insufficient-2026"):
            self.assertEqual((assessments[key]["status"], assessments[key]["score"]),
                             ("insufficient", None))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        self.assertEqual(profiles["denis-doksansky"]["appearances"][0]["institution"],
                         "ano")
        self.assertEqual(profiles["jan-lipavsky"]["appearances"][0]["institution"],
                         "ods")
        self.assertIn("bez skóre",
                      profiles["denis-doksansky"]["appearances"][0]["roleNote"])
        self.assertIn("bez osobního skóre",
                      profiles["jan-lipavsky"]["appearances"][0]["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("denis-doksansky", "ano"), ("jan-lipavsky", "ods")} <=
                        {(item["guest"], item["institution"])
                         for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "ntu"])
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("denis-doksansky", "jan-lipavsky"):
            self.assertEqual(images[key]["license"], "CC BY-SA 4.0")
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_agrofert_subsidy_debate_applies_party_scores_and_excludes_cultural(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "babis-ve-stretu-zajmu-zadny-armagedon-mini-knotek-"
                     "vrecionova-nase-pozice-je-tim-velmi")
        episode = json.loads((source / "broadcasts" / "2026-09-11.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-11", ["ANO", "ODS"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257309, False), (21257339, True), (21257373, True),
            (21257393, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Ondřej Knotek", "Veronika Vrecionová"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Ondřej Knotek", "economic", "relevant", "ano-economic-2025"),
            ("Ondřej Knotek", "cultural", "excluded", None),
            ("Veronika Vrecionová", "economic", "relevant", "ods-economic-2026"),
            ("Veronika Vrecionová", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for key, institution in (("ondrej-knotek", "ano"),
                                 ("veronika-vrecionova", "ods")):
            historical = next(item for item in profiles[key]["appearances"]
                              if item.get("archiveUrl") == recording)
            self.assertEqual(historical["institution"], institution)
            self.assertIn("schválené ekonomické skóre", historical["economic"])
        current = next(item for item in profiles["ondrej-knotek"]["appearances"]
                       if item["date"] == "2026-11-25")
        self.assertIn("bez dostatečného textového podkladu", current["economic"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("ondrej-knotek", "ano"),
                         ("veronika-vrecionova", "ods")} <=
                        {(item["guest"], item["institution"])
                         for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "jud"])
        current_source = ("https://radiozurnal.rozhlas.cz/"
                          "upravy-podpory-v-nezamestnanosti-zmeny-financovani-"
                          "verejnopravnich-medii-svoboda-9659034")
        self.assertEqual(credits[current_source]["presenter"], "Vladimír Kroc")
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("ondrej-knotek", "veronika-vrecionova"):
            self.assertEqual(images[key]["license"],
                             "European Parliament legal notice")
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_eu_debate_applies_stan_score_and_keeps_dostal_uncertain(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "co-zduraznila-ursula-von-der-leyenova-ve-svem-projevu-o-stavu-unie")
        episode = json.loads((source / "broadcasts" / "2026-09-17.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-17", ["STAN"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21257937, False), (21257967, True), (21258001, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Jan Farský", "Ondřej Dostál"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Jan Farský", "economic", "excluded", None),
            ("Jan Farský", "cultural", "relevant", "stan-cultural-2025"),
            ("Ondřej Dostál", "economic", "excluded", None),
            ("Ondřej Dostál", "cultural", "relevant",
             "ondrej-dostal-cultural-insufficient-2026"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["stan-cultural-2025"]["score"],
                          assessments["stan-cultural-2025"]["status"]), (2, "scored"))
        self.assertEqual((assessments["ondrej-dostal-cultural-insufficient-2026"]
                          ["score"],
                          assessments["ondrej-dostal-cultural-insufficient-2026"]
                          ["status"]), (None, "insufficient"))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        self.assertEqual(profiles["jan-farsky"]["appearances"][0]["institution"], "stan")
        self.assertNotIn("institution", profiles["ondrej-dostal"]["appearances"][0])
        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertIn(("jan-farsky", "stan"),
                      {(item["guest"], item["institution"]) for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "ntu"])
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("jan-farsky", "ondrej-dostal", "stan"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_september_budget_debate_scores_personal_positions_and_excludes_cultural(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "vlada-ma-podporit-rust-souhlasi-s-vydaji-v-rozpoctu-"
                     "ekonom-svejnar-musil-investice")
        episode = json.loads((source / "broadcasts" / "2026-09-03.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-03", []))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256457, False), (21256487, True), (21256521, True),
            (21256541, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Jan Švejnar", "Petr Musil"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["jan-svejnar-economic-2026"]["score"],
                          assessments["petr-musil-economic-2026"]["score"]),
                         (1, -1))
        self.assertIsNone(assessments["jan-svejnar-economic-2026"]["organization"])
        self.assertIsNone(assessments["petr-musil-economic-2026"]["organization"])
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Jan Švejnar", "economic", "relevant", "jan-svejnar-economic-2026"),
            ("Jan Švejnar", "cultural", "excluded", None),
            ("Petr Musil", "economic", "relevant", "petr-musil-economic-2026"),
            ("Petr Musil", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        svejnar = profiles["jan-svejnar"]["appearances"][0]
        musil = profiles["petr-musil"]["appearances"][0]
        self.assertEqual((svejnar["institution"],
                          svejnar["otherAffiliation"]["institution"]),
                         ("kolumbijska-univerzita", "cerge-ei"))
        self.assertEqual(musil["institution"], "narodni-rozpoctova-rada")
        self.assertIn("nepřebíráme", profiles["petr-musil"]["portraitNote"]["text"])
        self.assertIn("tři reprízy", musil["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertTrue({("jan-svejnar", "kolumbijska-univerzita"),
                         ("jan-svejnar", "cerge-ei"),
                         ("petr-musil", "narodni-rozpoctova-rada")} <=
                        {(item["guest"], item["institution"])
                         for item in affiliations})
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("cerge-ei", institutions)
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "vpl"])
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("jan-svejnar", "kolumbijska-univerzita"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())
        self.assertNotIn("petr-musil", images)
        self.assertNotIn("cerge-ei", images)

    def test_september_iceland_debate_excludes_both_axes_and_publishes_guest(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "island-odmitl-nevyhody-evropske-regulace-mini-dostal-"
                     "niedermayer-ukazuje-nesmirne-kratkou")
        episode = json.loads((source / "broadcasts" / "2026-09-02.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-02", ["TOP 09"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256346, False), (21256376, True), (21256409, True),
            (21256429, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Luděk Niedermayer", "Ondřej Dostál"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Luděk Niedermayer", "economic", "excluded", None),
            ("Luděk Niedermayer", "cultural", "excluded", None),
            ("Ondřej Dostál", "economic", "excluded", None),
            ("Ondřej Dostál", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        niedermayer = profiles["ludek-niedermayer"]["appearances"][0]
        dostal = next(item for item in profiles["ondrej-dostal"]["appearances"]
                      if item["date"] == "2026-09-02")
        self.assertEqual(niedermayer["institution"], "top-09")
        self.assertNotIn("institution", dostal)
        self.assertIn("nepoužijí", niedermayer["roleNote"])
        self.assertIn("tři reprízy", dostal["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertIn(("ludek-niedermayer", "top-09"),
                      {(item["guest"], item["institution"])
                       for item in affiliations})
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "jud"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["ludek-niedermayer"]["license"], "CC BY 2.0")
        self.assertTrue((ROOT / "site/public" /
                         images["ludek-niedermayer"]["image"].lstrip("/")).is_file())

    def test_september_presidential_powers_debate_excludes_both_axes(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "omezit-pravomoci-prezidenta-je-protiustavni-tvrdi-"
                     "nemcova-vondracek-vychazime-ze")
        episode = json.loads((source / "broadcasts" / "2026-09-01.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-09-01", ["ODS", "ANO"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21256235, False), (21256299, True), (21256319, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Miroslava Němcová", "Radek Vondráček"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Miroslava Němcová", "economic", "excluded", None),
            ("Miroslava Němcová", "cultural", "excluded", None),
            ("Radek Vondráček", "economic", "excluded", None),
            ("Radek Vondráček", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        nemcova = profiles["miroslava-nemcova"]["appearances"][0]
        vondracek = profiles["radek-vondracek"]["appearances"][0]
        self.assertEqual((nemcova["institution"], vondracek["institution"]),
                         ("ods", "ano"))
        self.assertIn("dvě reprízy", nemcova["roleNote"])
        self.assertIn("nepoužije", vondracek["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertIn(("miroslava-nemcova", "ods"), pairs)
        self.assertIn(("radek-vondracek", "ano"), pairs)
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "dci"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual(images["miroslava-nemcova"]["license"], "CC BY-SA 3.0")
        self.assertEqual(images["radek-vondracek"]["license"], "CC BY 2.0")
        for key in ("miroslava-nemcova", "radek-vondracek"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_august_pay_table_debate_scores_cmkos_and_marks_kzps_uncertain(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "bez-skrtu-reforma-platu-stala-100-miliard-zni-od-"
                     "podnikatelu-odbory-jde-o-zaminku-k")
        episode = json.loads((source / "broadcasts" / "2026-08-31.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-31", [
                             "Konfederace zaměstnavatelských a podnikatelských svazů ČR",
                             "ČMKOS",
                         ]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21201041, False), (21201105, True), (21256207, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Jiří Horecký", "Josef Středula"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["cmkos-economic-2026-08"]["score"],
                          assessments["cmkos-economic-2026-08"]["until"]),
                         (1, "2026-09-17"))
        self.assertEqual((assessments["kzps-economic-insufficient-2026"]["score"],
                          assessments["kzps-economic-insufficient-2026"]["status"]),
                         (None, "insufficient"))
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Jiří Horecký", "economic", "relevant",
             "kzps-economic-insufficient-2026"),
            ("Jiří Horecký", "cultural", "excluded", None),
            ("Josef Středula", "economic", "relevant", "cmkos-economic-2026-08"),
            ("Josef Středula", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        horecky = profiles["jiri-horecky"]["appearances"][0]
        stredula = next(item for item in profiles["josef-stredula"]["appearances"]
                        if item["date"] == "2026-08-31")
        self.assertEqual((horecky["institution"], stredula["institution"]),
                         ("kzps", "cmkos"))
        self.assertIn("bez číselného skóre", horecky["economic"])
        self.assertIn("historický institucionální posudek", stredula["economic"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        self.assertIn(("jiri-horecky", "kzps"),
                      {(item["guest"], item["institution"]) for item in affiliations})
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("kzps", institutions)
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "ntu"])
        images = json.loads((source / "profile-images.json").read_text())
        for key in ("jiri-horecky", "kzps"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_august_cat_castration_debate_applies_personal_and_party_scores(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "kastrace-toulavych-kocek-potrebujeme-rychle-reseni-"
                     "tvrdi-safrankova-z-spd-obce-je")
        episode = json.loads((source / "broadcasts" / "2026-08-28.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-28", ["SPD", "STAN"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21200747, False), (21200777, True), (21200811, True),
            (21200831, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Lucie Šafránková", "Tomáš Dubský"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        personal = assessments["lucie-safrankova-economic-2026"]
        self.assertEqual((personal["subject"], personal["organization"],
                          personal["score"], personal["status"]),
                         ("lucie-safrankova", "SPD", 1, "scored"))
        self.assertEqual(personal["evidenceHash"],
                         "d6586cd3c428e2ea5605b3c35ce1cc989708e97f46bcaee3bf3481ef50ee3edb")
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Lucie Šafránková", "economic", "relevant",
             "lucie-safrankova-economic-2026"),
            ("Lucie Šafránková", "cultural", "excluded", None),
            ("Tomáš Dubský", "economic", "relevant", "stan-economic-2025"),
            ("Tomáš Dubský", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        safrankova = profiles["lucie-safrankova"]["appearances"][0]
        dubsky = profiles["tomas-dubsky"]["appearances"][0]
        self.assertEqual((safrankova["institution"], dubsky["institution"]),
                         ("spd", "stan"))
        self.assertIn("osobní skóre +1", safrankova["economic"])
        self.assertIn("skóre STAN +1", dubsky["economic"])
        self.assertIn("tři reprízy", dubsky["roleNote"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({("lucie-safrankova", "spd"),
                         ("tomas-dubsky", "stan"),
                         ("tomas-dubsky", "smscr")} <= pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("smscr", institutions)
        self.assertIn("nevzniká číselné institucionální skóre",
                      institutions["smscr"]["finding"])
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lucie Vopálenská")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lucie Vopálenská", "esta"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertIn("publicistické užití", images["lucie-safrankova"]["license"])
        self.assertIn("mediálním balíčku", images["smscr"]["license"])
        for key in ("lucie-safrankova", "smscr"):
            self.assertTrue((ROOT / "site/public" /
                             images[key]["image"].lstrip("/")).is_file())

    def test_august_israel_debate_excludes_both_axes_and_separates_affiliations(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/rapi/view/episode/"
                     "a27101ef-f0cb-3598-aa78-6089a6492201")
        episode = json.loads((source / "broadcasts" / "2026-08-27.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-27", [
                             "Ministerstvo zahraničních věcí ČR",
                             "Prezident republiky",
                         ]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21200635, False), (21200665, True), (21200699, True),
            (21200719, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Petr Hladík", "Tomáš Petříček"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Petr Hladík", "economic", "excluded", None),
            ("Petr Hladík", "cultural", "excluded", None),
            ("Tomáš Petříček", "economic", "excluded", None),
            ("Tomáš Petříček", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        hladik = profiles["petr-hladik-diplomat"]["appearances"][0]
        petricek = profiles["tomas-petricek"]["appearances"][0]
        self.assertEqual((hladik["institution"], petricek["institution"]),
                         ("ministerstvo-zahranicnich-veci", "prezident-republiky"))
        self.assertIn("tři reprízy", hladik["roleNote"])
        self.assertIn("nepřenáší", petricek["roleNote"])
        self.assertIn("portraitNote", profiles["petr-hladik-diplomat"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({
            ("petr-hladik-diplomat", "ministerstvo-zahranicnich-veci"),
            ("tomas-petricek", "prezident-republiky"),
        } <= pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("ministerstvo-zahranicnich-veci", institutions)
        self.assertIn("prezident-republiky", institutions)
        self.assertIn("nepřenášejí", institutions["prezident-republiky"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "jud"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("petr-hladik-diplomat", images)
        self.assertEqual(images["tomas-petricek"]["license"], "Public Domain")
        self.assertTrue((ROOT / "site/public" /
                         images["tomas-petricek"]["image"].lstrip("/")).is_file())

    def test_august_building_heat_interview_excludes_both_axes(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/osobnost-plus/"
                     "nejdriv-stineni-pak-klimatizace-ta-urcite-patri-do-"
                     "nemocnic-nebo-domovu-pro-seniory")
        episodes = json.loads((source / "broadcasts" /
                               "2026-08-27.json").read_text())
        episode = next(item for item in episodes
                       if item["show"] == "Osobnost Plus")
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-27", [
                             "Rethink Architecture",
                             "České vysoké učení technické v Praze",
                         ]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200641, False), (21200681, True), (21200711, True),
        ])
        self.assertEqual(episode["guestCredits"], [{
            "name": "Kateřina Eklová",
            "capacity": "expertka na udržitelnost budov a architektury",
        }])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "excluded", None),
            ("cultural", "excluded", None),
        })
        self.assertEqual({(item["subject"], item["creditMethod"],
                           item["participantCount"]) for item in decisions},
                         {("katerina-eklova", "full-interview", 1)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        profile = profiles["katerina-eklova"]
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "rethink-architecture")
        self.assertIn("dvě reprízy", appearance["roleNote"])
        self.assertIn("nepřebírá", profile["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"])
                 for item in affiliations}
        self.assertTrue({("katerina-eklova", "rethink-architecture"),
                         ("katerina-eklova", "cvut")} <= pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("rethink-architecture", institutions)
        self.assertIn("nepřenášejí",
                      institutions["rethink-architecture"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Světlana Witowská")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Světlana Witowská", "esta"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("katerina-eklova", images)
        self.assertNotIn("rethink-architecture", images)

    def test_august_canada_trade_interview_excludes_both_axes(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/interview-plus/"
                     "usa-kanada-se-pretahuji-kdo-si-ukroji-vetsi-dil-"
                     "kolace-kazda-dohoda-ale-bude-horsi")
        episodes = json.loads((source / "broadcasts" /
                               "2026-08-27.json").read_text())
        episode = next(item for item in episodes
                       if item["show"] == "Interview Plus")
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-27", ["CERGE-EI",
                                         "New York University"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200647, False), (21200671, True), (21200723, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Jaroslav Borovička"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["axis"], item["status"], item["assessment"])
                          for item in decisions}, {
            ("economic", "excluded", None),
            ("cultural", "excluded", None),
        })
        self.assertEqual({(item["subject"], item["creditMethod"],
                           item["participantCount"]) for item in decisions},
                         {("jaroslav-borovicka", "full-interview", 1)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        profile = profiles["jaroslav-borovicka"]
        appearance = profile["appearances"][0]
        self.assertEqual(appearance["institution"], "cerge-ei")
        self.assertIn("dvě reprízy", appearance["roleNote"])
        self.assertIn("nepřebírá", profile["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"])
                 for item in affiliations}
        self.assertTrue({("jaroslav-borovicka", "cerge-ei"),
                         ("jaroslav-borovicka", "new-york-university")} <= pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("new-york-university", institutions)
        self.assertIn("nepřenáší",
                      institutions["new-york-university"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Pavlína Nečásková")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Pavlína Nečásková", "ert"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("jaroslav-borovicka", images)
        self.assertNotIn("new-york-university", images)

    def test_august_road_funding_debate_scores_personal_positions(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "kraje-nedostanou-penize-na-opravy-silnic-holis-je-"
                     "nemile-netolicky-musime-vazit-priority")
        episode = json.loads((source / "broadcasts" /
                              "2026-08-26.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-26", ["ANO", "3PK",
                                           "Asociace krajů ČR",
                                           "Zlínský kraj", "Pardubický kraj"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200524, False), (21200554, True), (21200587, True),
            (21200607, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Radim Holiš", "Martin Netolický"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        self.assertEqual((assessments["radim-holis-economic-2026"]["score"],
                          assessments["martin-netolicky-economic-2026"]["score"]),
                         (1, 1))
        self.assertEqual((assessments["radim-holis-economic-2026"]["organization"],
                          assessments["martin-netolicky-economic-2026"]["organization"]),
                         ("ANO", "3PK"))
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Radim Holiš", "economic", "relevant", "radim-holis-economic-2026"),
            ("Radim Holiš", "cultural", "excluded", None),
            ("Martin Netolický", "economic", "relevant",
             "martin-netolicky-economic-2026"),
            ("Martin Netolický", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item.get("scopeSource") == item["source"]
                            for item in decisions if item["status"] == "excluded"))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        holis = profiles["radim-holis"]
        netolicky = profiles["martin-netolicky"]
        self.assertEqual((holis["appearances"][0]["institution"],
                          netolicky["appearances"][0]["institution"]),
                         ("asociace-kraju-cr", "pardubicky-kraj"))
        self.assertIn("tři reprízy", holis["appearances"][0]["roleNote"])
        self.assertIn("portraitNote", holis)

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({
            ("radim-holis", "asociace-kraju-cr"),
            ("radim-holis", "zlinsky-kraj"),
            ("radim-holis", "ano"),
            ("martin-netolicky", "pardubicky-kraj"),
            ("martin-netolicky", "3pk"),
        } <= pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertTrue({"asociace-kraju-cr", "zlinsky-kraj",
                         "pardubicky-kraj", "3pk"} <= set(institutions))
        self.assertIn("nepřenáší", institutions["3pk"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "jud"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("radim-holis", images)
        self.assertEqual(images["martin-netolicky"]["license"], "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["martin-netolicky"]["image"].lstrip("/")).is_file())

    def test_august_farmland_debate_publishes_sourced_axis_exclusions(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "na-urodne-pude-se-stavi-sklady-haji-ano-predkupni-"
                     "pravo-zemedelcu-ods-podana-ruka")
        episode = json.loads((source / "broadcasts" /
                              "2026-08-25.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-25", ["ANO", "ODS"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200413, False), (21200477, True), (21200497, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Monika Oborná", "Petr Bendl"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Monika Oborná", "economic", "excluded", None),
            ("Monika Oborná", "cultural", "excluded", None),
            ("Petr Bendl", "economic", "excluded", None),
            ("Petr Bendl", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item["scopeSource"] == item["source"]
                            for item in decisions))
        self.assertTrue(all(item["quote"].strip() and item["reason"].strip()
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        oborna = profiles["monika-oborna"]
        bendl = profiles["petr-bendl"]
        self.assertEqual((oborna["appearances"][0]["institution"],
                          bendl["appearances"][0]["institution"]),
                         ("ano", "ods"))
        self.assertIn("dvě reprízy", oborna["appearances"][0]["roleNote"])
        self.assertIn("portraitNote", oborna)

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({("monika-oborna", "ano"),
                         ("petr-bendl", "ods")} <= pairs)
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "jud"])

        images = json.loads((source / "profile-images.json").read_text())
        self.assertNotIn("monika-oborna", images)
        self.assertEqual(images["petr-bendl"]["license"], "CC BY 2.0")
        self.assertTrue((ROOT / "site/public" /
                         images["petr-bendl"]["image"].lstrip("/")).is_file())

    def test_august_budget_rules_debate_applies_personal_and_party_scores(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/pro-proti/"
                     "jaka-budou-pravidla-pro-rozpocet")
        episode = json.loads((source / "broadcasts" /
                              "2026-08-24.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-24", ["ANO", "STAN"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200301, False), (21200365, True), (21200385, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Jana Murová", "Lucie Sedmihradská"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessment = next(item for item in reviewed["assessments"]
                          if item["id"] == "jana-murova-economic-2026")
        self.assertEqual((assessment["subject"], assessment["organization"],
                          assessment["axis"], assessment["score"],
                          assessment["status"]),
                         ("jana-murova", "ANO", "economic", 1, "scored"))
        self.assertEqual(assessment["evidenceHash"],
                         "e48fc32d6abaf20354e191fb169b80948802dec7ec2e1cd4886fc01d40e026d1")
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Jana Murová", "economic", "relevant",
             "jana-murova-economic-2026"),
            ("Jana Murová", "cultural", "excluded", None),
            ("Lucie Sedmihradská", "economic", "relevant",
             "stan-economic-2025"),
            ("Lucie Sedmihradská", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertTrue(all(item["quote"].strip() and item["reason"].strip()
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        murova = next(item for item in profiles["jana-murova"]["appearances"]
                      if item["date"] == "2026-08-24")
        sedmihradska = profiles["lucie-sedmihradska"]["appearances"][0]
        self.assertEqual((murova["institution"],
                          sedmihradska["institution"]), ("ano", "stan"))
        self.assertIn("dvě reprízy", sedmihradska["roleNote"])
        self.assertEqual(sedmihradska["otherAffiliation"]["institution"],
                         "vysoka-skola-ekonomicka-v-praze")

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({("jana-murova", "ano"),
                         ("lucie-sedmihradska", "stan"),
                         ("lucie-sedmihradska",
                          "vysoka-skola-ekonomicka-v-praze")} <= pairs)
        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"],
                         "Lukáš Matoška")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Lukáš Matoška", "esta"])

        duplicate_keys = []
        def detect_duplicates(pairs):
            duplicate_keys.extend(key for key, count in
                                  Counter(key for key, _ in pairs).items()
                                  if count > 1)
            return dict(pairs)
        images = json.loads((source / "profile-images.json").read_text(),
                            object_pairs_hook=detect_duplicates)
        self.assertEqual(duplicate_keys, [])
        self.assertEqual(images["lucie-sedmihradska"]["license"],
                         "CC BY-SA 4.0")
        self.assertTrue((ROOT / "site/public" /
                         images["lucie-sedmihradska"]["image"].lstrip("/")).is_file())

    def test_august_crisis_preparedness_publishes_guests_repeats_and_exclusions(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/chyba-systemu/"
                     "hasic-uhlik-odolny-obcan-odolna-spolecnost-odolny-"
                     "stat-tak-se-zvladaji-krize-ve")
        episode = json.loads((source / "broadcasts" /
                              "2026-08-22.json").read_text())[0]
        self.assertEqual((episode["date"], episode["organizations"]),
                         ("2026-08-22", ["Hasičský záchranný sbor ČR"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [
            (21200119, False), (21200226, True), (21200258, True),
            (21200277, True),
        ])
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Apolena Rychlíková", "David Klimeš", "Dušan Uhlík"])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] == recording]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Apolena Rychlíková", "economic", "excluded", None),
            ("Apolena Rychlíková", "cultural", "excluded", None),
            ("David Klimeš", "economic", "excluded", None),
            ("David Klimeš", "cultural", "excluded", None),
            ("Dušan Uhlík", "economic", "excluded", None),
            ("Dušan Uhlík", "cultural", "excluded", None),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 3)})
        self.assertTrue(all(item["scopeSource"].startswith("https://")
                            and item["quote"].strip() and item["reason"].strip()
                            for item in decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for profile_id in ("apolena-rychlikova", "david-klimes", "dusan-uhlik"):
            appearance = next(item for item in profiles[profile_id]["appearances"]
                              if item["date"] == "2026-08-22")
            self.assertIn("tři reprízy", appearance["roleNote"])
            self.assertIn("economicEvidence", appearance)
            self.assertIn("culturalEvidence", appearance)
        self.assertIn("oprávnění", profiles["dusan-uhlik"]["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertIn(("dusan-uhlik", "hasicsky-zachranny-sbor-cr"), pairs)
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        self.assertIn("hasicsky-zachranny-sbor-cr", institutions)
        self.assertIn("oddělen", institutions["hasicsky-zachranny-sbor-cr"]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[episode["creditSource"]]["presenter"], "Petr Vizina")
        self.assertEqual(credits[episode["creditSource"]]["byline"],
                         ["Petr Vizina", "ert"])
        images = json.loads((source / "profile-images.json").read_text())
        self.assertIn("manuálu vizuální identity",
                      images["hasicsky-zachranny-sbor-cr"]["license"])
        self.assertTrue((ROOT / "site/public" /
                         images["hasicsky-zachranny-sbor-cr"]["image"].lstrip("/")).is_file())

    def test_august_religion_and_medicine_publish_text_guests_and_exclusions(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" /
                               "2026-08-23.json").read_text())
        vertikala, leonardo = episodes
        self.assertEqual([item["name"] for item in vertikala["guestCredits"]],
                         ["Zdeněk Vojtíšek", "Jaroslav Šebek"])
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in vertikala["slots"]], [
            (21200199, False), (21200263, True),
        ])
        self.assertEqual([item["name"] for item in leonardo["guestCredits"]],
                         ["Martin Fried"])
        self.assertTrue(all(slot["repeat"] for slot in leonardo["slots"]))

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        recordings = {vertikala["source"], leonardo["source"]}
        decisions = [item for item in reviewed["appearances"]
                     if item["recording"] in recordings]
        self.assertEqual({(item["person"], item["axis"], item["status"],
                           item["assessment"]) for item in decisions}, {
            ("Zdeněk Vojtíšek", "economic", "excluded", None),
            ("Zdeněk Vojtíšek", "cultural", "excluded", None),
            ("Jaroslav Šebek", "economic", "excluded", None),
            ("Jaroslav Šebek", "cultural", "excluded", None),
            ("Martin Fried", "economic", "excluded", None),
            ("Martin Fried", "cultural", "excluded", None),
        })
        vertikala_decisions = [item for item in decisions
                               if item["recording"] == vertikala["source"]]
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in vertikala_decisions}, {("equal-share", 2)})
        fried_decisions = [item for item in decisions
                           if item["person"] == "Martin Fried"]
        self.assertTrue(all("creditMethod" not in item and
                            "participantCount" not in item
                            for item in fried_decisions))

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        self.assertIn("jednu premiéru a jednu reprízu",
                      profiles["zdenek-vojtisek"]["appearances"][0]["roleNote"])
        self.assertIn("tři reprízy",
                      profiles["martin-fried"]["appearances"][0]["roleNote"])
        self.assertIn("oprávnění",
                      profiles["martin-fried"]["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({
            ("zdenek-vojtisek", "husitska-teologicka-fakulta-uk"),
            ("jaroslav-sebek", "historicky-ustav-av-cr"),
            ("martin-fried", "ob-klinika"),
        }.issubset(pairs))
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        for institution_id in ("husitska-teologicka-fakulta-uk",
                               "historicky-ustav-av-cr", "ob-klinika"):
            self.assertIn("Logo nezveřejňujeme",
                          institutions[institution_id]["finding"])

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[vertikala["creditSource"]]["presenter"],
                         "Eva Hůlková")
        self.assertEqual(credits[leonardo["creditSource"]]["presenter"],
                         "Martina Mašková")
        images = json.loads((source / "profile-images.json").read_text())
        for profile_id in ("zdenek-vojtisek", "jaroslav-sebek"):
            self.assertEqual(images[profile_id]["license"], "CC BY-SA 3.0")
            self.assertTrue((ROOT / "site/public" /
                             images[profile_id]["image"].lstrip("/")).is_file())

    def test_august_news_profiles_publish_text_roles_without_unsupported_reviews(self):
        source = ROOT / "data/research"
        recording = ("https://www.mujrozhlas.cz/hlavni-zpravy-rozhovory-"
                     "komentare/unikatni-nahravka-z-prvnich-hodin-okupace-"
                     "vystavba-osady-na")
        episode = json.loads((source / "broadcasts" /
                              "2026-08-21.json").read_text())[0]
        self.assertEqual((episode["date"], episode["show"]),
                         ("2026-08-21",
                          "Hlavní zprávy – rozhovory a komentáře"))
        self.assertEqual([item["name"] for item in episode["guestCredits"]],
                         ["Petr Markovský", "Marek Čejka",
                          "Vladimír Koblížek"])
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in episode["slots"]], [(21200022, False)])

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        self.assertEqual([item for item in reviewed["appearances"]
                          if item["recording"] == recording], [])

        profiles = {item["id"]: item for item in
                    json.loads((source / "public-guest-profiles.json").read_text())}
        for profile_id in ("petr-markovsky", "marek-cejka",
                           "vladimir-koblizek"):
            appearance = profiles[profile_id]["appearances"][0]
            self.assertIn("jednu premiéru a žádnou reprízu",
                          appearance["roleNote"])
            self.assertIn("nelze", appearance["economic"])
            self.assertIn("nelze", appearance["cultural"])
            self.assertEqual(appearance["economicEvidence"]["author"],
                             "Vladimír Kroc a vpl")
            self.assertEqual(appearance["culturalEvidence"]["author"],
                             "Vladimír Kroc a vpl")
            self.assertIn("licenc", profiles[profile_id]["portraitNote"]["text"])

        affiliations = json.loads((source / "guest-affiliations.json").read_text())
        pairs = {(item["guest"], item["institution"]) for item in affiliations}
        self.assertTrue({
            ("petr-markovsky", "cesky-rozhlas"),
            ("marek-cejka", "blizkovychodni-podcast-marka-cejky"),
            ("marek-cejka", "masarykova-univerzita"),
            ("vladimir-koblizek", "plicni-klinika-fn-hradec-kralove"),
        }.issubset(pairs))
        institutions = {item["id"]: item for item in
                        json.loads((source / "institutions.json").read_text())}
        for institution_id in ("blizkovychodni-podcast-marka-cejky",
                               "plicni-klinika-fn-hradec-kralove"):
            self.assertIn("Logo nezveřejňujeme",
                          institutions[institution_id]["finding"])
            self.assertNotIn(institution_id,
                             json.loads((source / "profile-images.json").read_text()))

        credits = json.loads((source / "text-edition-credits.json").read_text())
        source_credits = credits[episode["creditSource"]]
        self.assertEqual(source_credits["presenter"], "Vladimír Kroc")
        self.assertEqual(source_credits["byline"], ["Vladimír Kroc", "vpl"])

    def test_organizational_proposals_reconcile_with_november_airtime(self):
        # All represented guests in this reviewed window appeared in one capacity
        # per episode. Every current candidate predates the earliest interview.
        source = ROOT/"data/research"
        window = json.loads((source/"windows/2026-11-27.json").read_text())
        proposals = json.loads((source/"organization-proposals.json").read_text())
        for axis in ("economic", "cultural"):
            active = {}
            for proposal in proposals:
                if proposal["axis"] != axis:
                    continue
                if proposal.get("until") and proposal["until"] <= window["first"]:
                    continue
                self.assertLessEqual(proposal["since"], window["first"])
                self.assertIsNone(proposal.get("until"))
                name = proposal["organization"]
                self.assertNotIn(name, active)
                self.assertEqual(proposal["decision"], "pending")
                self.assertTrue(proposal["evidence"]["quote"].strip())
                active[name] = proposal["proposedScore"]
            minutes = sum(amount for name, amount in window["organizationMinutes"].items() if name in active)
            self.assertAlmostEqual(minutes, window["includingProposals"][axis]["scoredMinutes"])

    def test_august_nineteenth_profiles_scores_and_relevance_are_traceable(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-08-19.json").read_text())
        self.assertEqual({episode["show"] for episode in episodes}, {
            "Pro a proti", "Interview Plus", "Dvacet minut Radiožurnálu",
        })

        debate = next(episode for episode in episodes
                      if episode["show"] == "Pro a proti")
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in debate["slots"]], [
            (21199784, False), (21199814, True),
            (21199847, True), (21199867, True),
        ])
        self.assertEqual({item["name"] for item in debate["guestCredits"]},
                         {"Renata Vesecká", "Petra Naskosová"})

        reviewed = json.loads((source / "reviewed-contributions.json").read_text())
        assessments = {item["id"]: item for item in reviewed["assessments"]}
        expected = {
            "renata-vesecka-cultural-2026-08":
                ("renata-vesecka", "cultural", -1, None),
            "petra-naskosova-cultural-2026-08":
                ("petra-naskosova", "cultural", 1, None),
            "odborovy-svaz-statnich-organu-a-organizaci-economic-2026":
                ("odborovy-svaz-statnich-organu-a-organizaci", "economic", 1,
                 "Odborový svaz státních orgánů a organizací"),
        }
        for assessment_id, values in expected.items():
            assessment = assessments[assessment_id]
            self.assertEqual((assessment["subject"], assessment["axis"],
                              assessment["score"], assessment["organization"]),
                             values)
            self.assertEqual((assessment["decision"], assessment["status"],
                              assessment["publishable"]),
                             ("approved", "scored", True))
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

        decisions = [item for item in reviewed["appearances"]
                     if item["date"] == "2026-08-19"]
        self.assertEqual(len(decisions), 8)
        self.assertEqual(sum(item["status"] == "excluded" for item in decisions), 5)
        self.assertEqual(sum(item["status"] == "relevant" for item in decisions), 3)
        cultural = {(item["person"], item["assessment"])
                    for item in decisions
                    if item["recording"] == debate["source"]
                    and item["axis"] == "cultural"}
        self.assertEqual(cultural, {
            ("Renata Vesecká", "renata-vesecka-cultural-2026-08"),
            ("Petra Naskosová", "petra-naskosova-cultural-2026-08"),
        })
        for item in decisions:
            if item["recording"] == debate["source"]:
                self.assertEqual((item["creditMethod"], item["participantCount"]),
                                 ("equal-share", 2))

        profiles = {item["id"]: item for item in json.loads(
            (source / "public-guest-profiles.json").read_text())}
        self.assertTrue({"renata-vesecka", "petra-naskosova",
                         "petra-prochazkova", "pavel-bednar"}.issubset(profiles))
        self.assertIn("patří osobně", profiles["petra-naskosova"]
                      ["appearances"][0]["roleNote"])
        self.assertIn("OSSOO +1", profiles["pavel-bednar"]
                      ["appearances"][0]["economic"])

        images = json.loads((source / "profile-images.json").read_text())
        self.assertEqual((images["renata-vesecka"]["license"],
                          images["petra-prochazkova"]["license"]),
                         ("CC BY-SA 3.0", "CC BY 4.0"))
        for profile_id in ("renata-vesecka", "petra-prochazkova"):
            self.assertTrue((ROOT / "site/public" /
                             images[profile_id]["image"].lstrip("/")).is_file())

        institutions = {item["id"]: item for item in json.loads(
            (source / "institutions.json").read_text())}
        self.assertIn("ČAK", institutions["ceska-advokatni-komora"]["finding"])
        self.assertIn("+1", institutions[
            "odborovy-svaz-statnich-organu-a-organizaci"]["axisNotes"][0]["reason"])
        self.assertNotIn("ceska-advokatni-komora", images)
        self.assertNotIn("odborovy-svaz-statnich-organu-a-organizaci", images)

        affiliations = {(item["guest"], item["institution"]) for item in
                        json.loads((source / "guest-affiliations.json").read_text())}
        self.assertTrue({
            ("renata-vesecka", "motoriste-sobe"),
            ("petra-naskosova", "ceska-advokatni-komora"),
            ("petra-prochazkova", "denik-n"),
            ("pavel-bednar", "odborovy-svaz-statnich-organu-a-organizaci"),
        }.issubset(affiliations))

        credits = json.loads((source / "text-edition-credits.json").read_text())
        self.assertEqual(credits[debate["creditSource"]]["presenter"],
                         "Lukáš Matoška")

    def test_august_eighteenth_profiles_scores_and_schedule_are_traceable(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-08-18.json").read_text())
        self.assertEqual([episode["show"] for episode in episodes], [
            "Pro a proti", "Interview Plus", "Dvacet minut Radiožurnálu",
        ])
        self.assertEqual([[slot["id"] for slot in episode["slots"]]
                          for episode in episodes], [
            [21199673, 21199737, 21199757],
            [21199685, 21199709, 21199761],
            [21199716, 21199743, 21199766],
        ])
        self.assertEqual([item["name"] for item in episodes[1]["guestCredits"]],
                         ["Daniel Kortus"])

        batch = json.loads((source / "text-batches" / "2026-08-18.json").read_text())
        assessments = {item["id"]: item for item in batch["assessments"]}
        expected = {
            "igor-cerveny-economic-2026-08":
                ("igor-cerveny", "economic", 1, None, "scored"),
            "petra-peckova-economic-2026-08":
                ("petra-peckova", "economic", 1, None, "scored"),
            "arnika-economic-insufficient-2026-08":
                ("arnika", "economic", None, "Arnika", "insufficient"),
        }
        for assessment_id, values in expected.items():
            assessment = assessments[assessment_id]
            self.assertEqual((assessment["subject"], assessment["axis"],
                              assessment["score"], assessment["organization"],
                              assessment["status"]), values)
            self.assertEqual((assessment["decision"], assessment["publishable"]),
                             ("approved", True))
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 8)
        self.assertEqual(sum(item["status"] == "excluded" for item in decisions), 5)
        self.assertEqual(sum(item["status"] == "relevant" for item in decisions), 3)
        self.assertEqual({item["assessment"] for item in decisions
                          if item["status"] == "relevant"}, set(expected))

        debate_decisions = [item for item in decisions
                            if item["edition"] == episodes[0]["source"]]
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in debate_decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in batch["guestProfiles"]}
        self.assertTrue({"martin-skalsky", "daniel-kortus", "petra-peckova"}
                        .issubset(profiles))
        self.assertIn("nedostatek podkladů", profiles["martin-skalsky"]
                      ["appearances"][0]["economic"])
        self.assertIn("osobní ekonomické skóre +1", profiles["petra-peckova"]
                      ["appearances"][0]["economic"])

        images = batch["images"]
        for profile_id in ("martin-skalsky", "daniel-kortus", "petra-peckova",
                           "stredocesky-kraj"):
            self.assertTrue((ROOT / "site/public" /
                             images[profile_id]["image"].lstrip("/")).is_file())
        self.assertNotIn("arnika", images)
        self.assertNotIn("klimatomluva", images)

        institutions = {item["id"]: item for item in batch["institutions"]}
        self.assertTrue({"arnika", "klimatomluva", "stredocesky-kraj"}
                        .issubset(institutions))
        self.assertIn("Logo nezveřejňujeme", institutions["arnika"]["finding"])
        self.assertIn("veřejné doméně", institutions["stredocesky-kraj"]["finding"])

        affiliations = {(item["guest"], item["institution"])
                        for item in batch["affiliations"]}
        self.assertTrue({
            ("igor-cerveny", "motoriste-sobe"),
            ("martin-skalsky", "arnika"),
            ("daniel-kortus", "klimatomluva"),
            ("petra-peckova", "stan"),
            ("petra-peckova", "stredocesky-kraj"),
        }.issubset(affiliations))

        credits = batch["credits"]
        self.assertEqual([credits[episode["creditSource"]]["presenter"]
                          for episode in episodes],
                         ["Lukáš Matoška", "Petr Vizina", "Vladimír Kroc"])

    def test_august_seventeenth_profiles_scores_and_schedule_are_traceable(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-08-17.json").read_text())
        self.assertEqual([episode["show"] for episode in episodes], [
            "Pro a proti", "Interview Plus", "Dvacet minut Radiožurnálu",
        ])
        self.assertEqual([[slot["id"] for slot in episode["slots"]]
                          for episode in episodes], [
            [21199561, 21199625, 21199645],
            [21199573, 21199597, 21199649],
            [21199604, 21199631, 21199657],
        ])
        self.assertEqual({item["name"] for item in episodes[0]["guestCredits"]},
                         {"Martin Pýcha", "Jaroslav Šebek"})

        batch = json.loads((source / "text-batches" / "2026-08-17.json").read_text())
        assessments = {item["id"]: item for item in batch["assessments"]}
        expected = {
            "zemedelsky-svaz-cr-economic-2026-08":
                ("zemedelsky-svaz-cr", "economic", 1,
                 "Zemědělský svaz ČR", "scored"),
            "asz-cr-economic-insufficient-2026-08":
                ("asz-cr", "economic", None,
                 "Asociace soukromého zemědělství ČR", "insufficient"),
            "vojtech-kotecky-economic-2026-08":
                ("vojtech-kotecky", "economic", 1, None, "scored"),
            "radim-tolasz-economic-insufficient-2026-08":
                ("radim-tolasz", "economic", None, None, "insufficient"),
        }
        for assessment_id, values in expected.items():
            assessment = assessments[assessment_id]
            self.assertEqual((assessment["subject"], assessment["axis"],
                              assessment["score"], assessment["organization"],
                              assessment["status"]), values)
            self.assertEqual((assessment["decision"], assessment["publishable"]),
                             ("approved", True))
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 8)
        self.assertEqual(sum(item["status"] == "excluded" for item in decisions), 4)
        self.assertEqual(sum(item["status"] == "relevant" for item in decisions), 4)
        self.assertEqual({item["assessment"] for item in decisions
                          if item["status"] == "relevant"}, set(expected))
        debate_decisions = [item for item in decisions
                            if item["edition"] == episodes[0]["source"]]
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in debate_decisions}, {("equal-share", 2)})

        profiles = {item["id"]: item for item in batch["guestProfiles"]}
        self.assertEqual(set(profiles), {
            "martin-pycha", "jaroslav-sebek-asz", "vojtech-kotecky", "radim-tolasz",
        })
        self.assertIn("institucionální ekonomické skóre +1",
                      profiles["martin-pycha"]["appearances"][0]["economic"])
        self.assertIn("nedostatek podkladů",
                      profiles["jaroslav-sebek-asz"]["appearances"][0]["economic"])
        self.assertIn("nepřenáší se na ČHMÚ",
                      profiles["radim-tolasz"]["appearances"][0]["roleNote"])
        self.assertIn("stejnojmenného historika",
                      profiles["jaroslav-sebek-asz"]["portraitNote"]["text"])

        images = batch["images"]
        self.assertEqual((images["vojtech-kotecky"]["license"],
                          images["radim-tolasz"]["license"]),
                         ("CC BY 4.0", "CC BY-SA 4.0"))
        for profile_id in ("vojtech-kotecky", "radim-tolasz"):
            self.assertTrue((ROOT / "site/public" /
                             images[profile_id]["image"].lstrip("/")).is_file())
        self.assertNotIn("martin-pycha", images)
        self.assertNotIn("jaroslav-sebek-asz", images)

        institutions = {item["id"]: item for item in batch["institutions"]}
        self.assertEqual(set(institutions), {
            "zemedelsky-svaz-cr", "centrum-pro-otazky-zivotniho-prostredi-uk",
        })
        self.assertIn("Logo nezveřejňujeme",
                      institutions["zemedelsky-svaz-cr"]["finding"])
        self.assertIn("nepřenáší se na centrum",
                      institutions["centrum-pro-otazky-zivotniho-prostredi-uk"]["finding"])

        credits = batch["credits"]
        self.assertEqual([credits[episode["creditSource"]]["presenter"]
                          for episode in episodes],
                         ["Lukáš Matoška", "Petr Vizina", "Vladimír Kroc"])

    def test_august_sixteenth_repeat_profile_and_exclusions_are_traceable(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" /
                               "2026-08-15_2026-08-16.json").read_text())
        self.assertEqual(len(episodes), 1)
        episode = episodes[0]
        self.assertEqual((episode["show"], episode["date"]),
                         ("Osobnost Plus", "2026-08-15"))
        self.assertEqual([slot["id"] for slot in episode["slots"]],
                         [21199377, 21199421, 21199494])
        self.assertEqual([slot["repeat"] for slot in episode["slots"]],
                         [False, True, True])
        self.assertTrue(episode["slots"][-1]["start"].startswith("2026-08-16"))
        self.assertEqual(episode["guestCredits"], [{
            "name": "Jan Payne",
            "capacity": "neurolog, filozof a lékařský etik",
        }])
        self.assertEqual(episode["organizations"], [])

        batch = json.loads((source / "text-batches" /
                            "2026-08-16.json").read_text())
        self.assertEqual(batch["date"], "2026-08-16")
        self.assertNotIn("assessments", batch)
        profile = batch["guestProfiles"][0]
        self.assertEqual((profile["id"], profile["name"]),
                         ("jan-payne", "Jan Payne"))
        appearance = profile["appearances"][0]
        self.assertIsNone(appearance["institution"])
        self.assertIn("vlastní osobní kapacitě", appearance["roleNote"])
        self.assertIn("druhá byla odvysílána 16. srpna", appearance["roleNote"])
        self.assertIn("nepřenášejí", appearance["roleNote"])
        self.assertIn("Fotografii proto nepřebíráme",
                      profile["portraitNote"]["text"])
        self.assertNotIn("images", batch)

        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 2)
        self.assertEqual({item["axis"] for item in decisions},
                         {"economic", "cultural"})
        self.assertEqual({item["status"] for item in decisions}, {"excluded"})
        self.assertEqual({item["subject"] for item in decisions}, {"jan-payne"})
        self.assertEqual({item["organization"] for item in decisions}, {None})
        self.assertTrue(all("premiéře a obou reprízách" in item["reason"]
                            for item in decisions))

        affiliation = batch["affiliations"][0]
        self.assertEqual((affiliation["guest"], affiliation["institution"]),
                         ("jan-payne", "univerzita-karlova"))
        self.assertIn("Centra pro bioetiku", affiliation["role"])
        credit = batch["credits"][episode["creditSource"]]
        self.assertEqual(credit["presenter"], "Barbora Tachecí")
        self.assertEqual(credit["byline"], ["Barbora Tachecí", "esta"])

    def test_august_fourteenth_profiles_roles_and_exclusions_are_traceable(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" /
                               "2026-08-14.json").read_text())
        self.assertEqual([episode["show"] for episode in episodes],
                         ["Pro a proti", "Osobnost Plus", "Interview Plus",
                          "Dvacet minut Radiožurnálu", "Hovory",
                          "Vinohradská 12", "Online Plus"])
        self.assertEqual([[slot["id"] for slot in episode["slots"]]
                          for episode in episodes], [
            [21199267, 21199297, 21199331, 21199351],
            [21199273, 21199313, 21199343],
            [21199279, 21199303, 21199360],
            [21199310, 21199337],
            [21199329, 21199345],
            [21199270, 21199319, 21199338],
            [21199276, 21199325, 21199428, 21199453],
        ])
        self.assertEqual([[slot["repeat"] for slot in episode["slots"]]
                          for episode in episodes], [
            [False, True, True, True],
            [False, True, True],
            [False, True, True],
            [False, True],
            [False, True],
            [False, True, True],
            [False, True, True, True],
        ])
        self.assertTrue(all(episode["slots"][-1]["start"]
                            .startswith(("2026-08-15", "2026-08-16"))
                            for episode in episodes))
        self.assertEqual({item["name"] for item in episodes[0]["guestCredits"]},
                         {"Jan Bárta", "Zdeněk Zacpal"})
        self.assertEqual(episodes[1]["guestCredits"], [{
            "name": "Radek Provázek",
            "capacity": "lektor angličtiny a autor",
        }])
        self.assertEqual([episode["guestCredits"][0]["name"]
                          for episode in episodes[2:]],
                         ["Martin Novák", "Tomáš Maier", "Barbara Benish",
                          "Tereza Matějčková", "Petr Koubský"])

        batch = json.loads((source / "text-batches" /
                            "2026-08-14.json").read_text())
        self.assertEqual(batch["date"], "2026-08-14")
        self.assertNotIn("images", batch)
        profiles = {item["id"]: item for item in batch["guestProfiles"]}
        self.assertEqual(set(profiles), {
            "jan-barta-radecky", "zdenek-zacpal", "radek-provazek",
            "martin-novak", "tomas-maier", "barbara-benish",
            "tereza-matejckova", "petr-koubsky",
        })
        self.assertIn("Posudky patří spolku",
                      profiles["jan-barta-radecky"]["appearances"][0]["roleNote"])
        self.assertIsNone(profiles["zdenek-zacpal"]
                          ["appearances"][0]["institution"])
        self.assertIn("osobní postoj", profiles["radek-provazek"]
                      ["appearances"][0]["roleNote"])
        self.assertIn("nikoli o vystoupení jménem redakce",
                      profiles["martin-novak"]["appearances"][0]["roleNote"])
        self.assertIn("schválený posudek proto zůstává bez číselného skóre",
                      profiles["tomas-maier"]["appearances"][0]["economic"])
        self.assertIn("Posudky se vztahují k instituci".lower(),
                      profiles["barbara-benish"]["appearances"][0]
                      ["roleNote"].lower())
        self.assertIn("osobní odborný výklad",
                      profiles["tereza-matejckova"]["appearances"][0]
                      ["roleNote"])
        self.assertIn("oba posudky patří Koubskému osobně".lower(),
                      profiles["petr-koubsky"]["appearances"][0]
                      ["roleNote"].lower())
        self.assertTrue(all("nepřebíráme" in item["portraitNote"]["text"]
                            for item in profiles.values()))

        assessments = {item["id"]: item for item in batch["assessments"]}
        assessment = assessments["tomas-maier-economic-insufficient-2026-08"]
        self.assertEqual((assessment["id"], assessment["subject"],
                          assessment["axis"], assessment["status"],
                          assessment["score"]),
                         ("tomas-maier-economic-insufficient-2026-08",
                          "tomas-maier", "economic", "insufficient", None))
        self.assertTrue(assessment["publishable"])
        self.assertEqual(assessment["decision"], "approved")
        self.assertEqual({(item["subject"], item["axis"], item["status"],
                           item["score"]) for item in assessments.values()}, {
            ("tomas-maier", "economic", "insufficient", None),
            ("petr-koubsky", "economic", "insufficient", None),
            ("petr-koubsky", "cultural", "insufficient", None),
        })

        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 16)
        self.assertEqual({item["axis"] for item in decisions},
                         {"economic", "cultural"})
        self.assertEqual({item["status"] for item in decisions},
                         {"excluded", "relevant"})
        relevant = [item for item in decisions if item["status"] == "relevant"]
        self.assertEqual([(item["subject"], item["axis"], item["assessment"])
                          for item in relevant], [
            ("tomas-maier", "economic", assessment["id"]),
            ("petr-koubsky", "economic",
             "petr-koubsky-economic-insufficient-2026-08"),
            ("petr-koubsky", "cultural",
             "petr-koubsky-cultural-insufficient-2026-08"),
        ])
        self.assertTrue(all(item["assessment"] is None
                            for item in decisions if item["status"] == "excluded"))
        debate_decisions = [item for item in decisions
                            if item["edition"] == episodes[0]["source"]]
        self.assertEqual(len(debate_decisions), 4)
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in debate_decisions}, {("equal-share", 2)})
        self.assertTrue(all("premiéře a třech reprízách" in item["reason"]
                            for item in debate_decisions))
        interview_decisions = [item for item in decisions
                               if item["edition"] == episodes[1]["source"]]
        self.assertTrue(all("premiéře a obou reprízách" in item["reason"]
                            for item in interview_decisions))
        novak_decisions = [item for item in decisions
                           if item["edition"] == episodes[2]["source"]]
        self.assertTrue(all("premiéře a obou reprízách" in item["reason"]
                            for item in novak_decisions))
        maier_decisions = [item for item in decisions
                           if item["edition"] == episodes[3]["source"]]
        self.assertEqual({(item["axis"], item["status"])
                          for item in maier_decisions}, {
            ("economic", "relevant"), ("cultural", "excluded"),
        })
        benish_decisions = [item for item in decisions
                            if item["edition"] == episodes[4]["source"]]
        self.assertEqual({item["subject"] for item in benish_decisions},
                         {"artmill"})
        self.assertEqual({item["capacity"] for item in benish_decisions},
                         {"institution"})
        matejckova_decisions = [item for item in decisions
                                if item["edition"] == episodes[5]["source"]]
        self.assertEqual({item["status"] for item in matejckova_decisions},
                         {"excluded"})
        self.assertTrue(all("premiéře a obou reprízách" in item["reason"]
                            for item in matejckova_decisions))
        koubsky_decisions = [item for item in decisions
                             if item["edition"] == episodes[6]["source"]]
        self.assertEqual({item["status"] for item in koubsky_decisions},
                         {"relevant"})
        self.assertEqual({item["axis"] for item in koubsky_decisions},
                         {"economic", "cultural"})
        self.assertTrue(all("premiéru a tři reprízy" in item["reason"]
                            for item in koubsky_decisions))

        institutions = {item["id"]: item for item in batch["institutions"]}
        self.assertEqual(set(institutions), {
            "spolek-radecky-praha", "ceska-zemedelska-univerzita-v-praze",
            "artmill",
        })
        self.assertTrue(all("Logo nezveřejňujeme" in item["finding"]
                            for item in institutions.values()))
        affiliations = {(item["guest"], item["institution"])
                        for item in batch["affiliations"]}
        self.assertEqual(affiliations, {
            ("jan-barta-radecky", "spolek-radecky-praha"),
            ("martin-novak", "seznam-zpravy"),
            ("tomas-maier", "ceska-zemedelska-univerzita-v-praze"),
            ("barbara-benish", "artmill"),
            ("tereza-matejckova", "echo24"),
            ("petr-koubsky", "denik-n"),
        })
        self.assertEqual([batch["credits"][episode["creditSource"]]["presenter"]
                          for episode in episodes],
                         ["Lucie Vopálenská", "Světlana Witowská",
                          "Pavlína Nečásková", "Vladimír Kroc",
                          "Markéta Vozková", "Matěj Skalický",
                          "David Slížek"])

    def test_ceuta_debate_separates_personal_party_and_institution_scores(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-08-13.json").read_text())
        self.assertEqual(len(episodes), 1)
        episode = episodes[0]
        self.assertEqual({credit["name"] for credit in episode["guestCredits"]},
                         {"Alexandr Vondra", "Martin Rozumek"})
        self.assertEqual(episode["organizations"],
                         ["ODS", "Organizace pro pomoc uprchlíkům"])
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21199155, False), (21199185, True)])

        batch = json.loads((source / "text-batches" / "2026-08-13.json").read_text())
        assessments = {item["id"]: item for item in batch["assessments"]}
        self.assertEqual({(item["subject"], item["axis"], item["status"],
                           item["score"]) for item in assessments.values()}, {
            ("alexandr-vondra", "cultural", "scored", -1),
            ("organizace-pro-pomoc-uprchlikum", "economic", "insufficient", None),
            ("organizace-pro-pomoc-uprchlikum", "cultural", "scored", 0),
        })
        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({(item["person"], item["axis"], item["assessment"])
                          for item in decisions}, {
            ("Alexandr Vondra", "economic", "ods-economic-2026"),
            ("Alexandr Vondra", "cultural", "alexandr-vondra-cultural-2026-08"),
            ("Martin Rozumek", "economic",
             "organizace-pro-pomoc-uprchlikum-economic-insufficient-2026-08"),
            ("Martin Rozumek", "cultural",
             "organizace-pro-pomoc-uprchlikum-cultural-2026-08"),
        })
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertEqual(batch["institutions"][0]["id"],
                         "organizace-pro-pomoc-uprchlikum")
        self.assertEqual(batch["institutions"][0]["logoRules"],
                         "https://www.opu.cz/o-nas/")
        self.assertIn("licenci", batch["institutions"][0]["finding"])
        profile = batch["guestProfiles"][0]
        self.assertEqual(profile["id"], "martin-rozumek")
        self.assertIn("Fotografii proto nepřebíráme",
                      profile["portraitNote"]["text"])
        patch = batch["guestProfilePatches"][0]
        self.assertEqual(patch["id"], "alexandr-vondra")
        self.assertIn("nepřiřazujeme", patch["appearances"][0]["roleNote"])
        self.assertEqual(batch["credits"][episode["creditSource"]]["presenter"],
                         "Lucie Vopálenská")

    def test_school_phone_debate_scores_people_not_their_schools(self):
        source = ROOT / "data/research"
        episodes = json.loads((source / "broadcasts" / "2026-08-12.json").read_text())
        self.assertEqual(len(episodes), 1)
        episode = episodes[0]
        self.assertEqual({credit["name"] for credit in episode["guestCredits"]},
                         {"Michaela Pažoutová", "Petr Hlinka"})
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21199044, False), (21199074, True),
                          (21199107, True), (21199127, True)])

        batch = json.loads((source / "text-batches" / "2026-08-12.json").read_text())
        assessments = {item["id"]: item for item in batch["assessments"]}
        self.assertEqual({(item["subject"], item["axis"], item["score"])
                          for item in assessments.values()}, {
            ("michaela-pazoutova", "cultural", -1),
            ("petr-hlinka", "cultural", 0),
        })
        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({(item["person"], item["axis"], item["status"])
                          for item in decisions}, {
            ("Michaela Pažoutová", "economic", "excluded"),
            ("Michaela Pažoutová", "cultural", "relevant"),
            ("Petr Hlinka", "economic", "excluded"),
            ("Petr Hlinka", "cultural", "relevant"),
        })
        self.assertTrue(all("assessment" not in item
                            for item in decisions if item["status"] == "excluded"))
        self.assertEqual({(item["creditMethod"], item["participantCount"])
                          for item in decisions}, {("equal-share", 2)})
        self.assertEqual({item["id"] for item in batch["institutions"]}, {
            "zakladni-skola-mnisek-pod-brdy", "zakladni-skola-dobris",
        })
        self.assertTrue(all("nepřenáší" in item["finding"]
                            for item in batch["institutions"]))
        self.assertTrue(all("Fotografii proto nepřebíráme"
                            in profile["portraitNote"]["text"]
                            for profile in batch["guestProfiles"]))
        self.assertEqual(batch["credits"][episode["creditSource"]]["presenter"],
                         "Lucie Vopálenská")
