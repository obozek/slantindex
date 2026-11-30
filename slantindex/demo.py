"""A deterministic fictional editorial collection for exercising publication."""
from datetime import date, datetime, time, timedelta
import hashlib
from .schedule import PRAGUE


def demo_pack(last: date):
    doc = lambda key, **values: dict(id=key, revision=1, **values)
    entities = [doc(key, name=label, type=kind) for key, label, kind in (
        ("a","Host A","person"), ("b","Host B","person"), ("c","Host C","person"),
        ("d","Host D","person"), ("m","Moderátorka M","person"),
        ("ustav","Modelový ústav","institution"), ("strana","Modelová strana","party"))]
    shows = [doc("rozhovor", name="Rozhovor ve studiu", genre="PUB"),
             doc("magazin",name="Magazín o společnosti a veřejných institucích",genre="PUB")]
    evidence = "#doklad-model"
    def assessment(subject, axis, score, status="scored"):
        key = subject+"-"+axis
        return doc(key, subject=subject, axis=axis, since="2000-01-01", until=None,
                   status=status, score=score, decision="approved", publishable=True, editor="Demo",
                   reason="Modelový podklad pro ověření výpočtu.", reviewedAt=str(last),
                   evidence=dict(author="Modelový dokument", date=str(last), url=evidence,
                                 quote="Syntetický údaj pro kontrolu výpočtu.", locator="Příklad 1"),
                   proposal=dict(model="synthetic-fixture", promptVersion="fixture-1",
                                 rationale="Arithmetic fixture", confidence="fixture",
                                 inputHash=hashlib.sha256(key.encode()).hexdigest()))
    reviews = [assessment("a","economic",1), assessment("ustav","economic",-1),
               assessment("strana","economic",2), assessment("a","cultural",0),
               assessment("ustav","cultural",1), assessment("strana","cultural",-2),
               assessment("d","economic",None,"disputed")]
    episodes, airings = [], []
    def appearance(roles, capacity="independent", org=None):
        return dict(roles=roles, capacity=capacity, represents=org, source=evidence,
                    passage="Syntetické obsazení uvedené ve vstupním příkladu.")
    for n, offset in enumerate(range(119, -1, -3)):
        day = last-timedelta(days=offset)
        ep = f"dil-{n+1:02}"
        show = shows[n%2]["id"]
        guests = ("a","b","c","d") if n%3 == 0 else (("b","c") if n%2 else ("a","c"))
        apps = {p:appearance(["guest"]) for p in guests}
        if "b" in apps:
            apps["b"] = appearance(["guest","commentator"],"institution","ustav")
        apps["c"] = appearance(["guest"],"politician","strana")
        apps["m"] = appearance(["presenter","staff"] if n%4 == 0 else ["presenter"])
        episodes.append(doc(ep, title=f"Modelová debata č. {n+1}", show=show, made=str(day),
                            source=evidence, appearances=apps))
        start = datetime.combine(day,time(10),PRAGUE)
        segs = [dict(start=0,end=1500,people=list(guests),complete=True,estimated=False),
                dict(start=1500,end=1800,people=["m"],complete=True,estimated=False)]
        for repeat in ([False,True] if n%3 == 0 and offset else [False]):
            moment = start+timedelta(days=int(repeat))
            segments = segs if not repeat else [dict(segs[0],end=900)]
            length = segments[-1]["end"]
            airings.append(doc(f"{ep}-{'repriza' if repeat else 'premiera'}",episode=ep,
                               station="cro-plus", kind="repeat" if repeat else "first",
                               start=moment.isoformat(),end=(moment+timedelta(seconds=length)).isoformat(),
                               source=evidence,segments=segments))
    return dict(mode="demo",entity=entities,show=shows,episode=episodes,airing=airings,assessment=reviews)
