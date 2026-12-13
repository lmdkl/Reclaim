"""Deterministic fake cast of contacts for Riley Park's inbox."""
from __future__ import annotations

import hashlib
import random

RILEY_NAME = "Riley Park"
RILEY_FIRST = "Riley"
RILEY_LAST = "Park"
RILEY_ADDR = "riley.park@gmail.com"

FIRST = """Aaron Abigail Adam Adriana Aisha Alan Alejandra Alex Alexis Alice Alicia Amanda Amara Amir Amy Andre Andrea Andrew
Angela Anika Anna Anthony Ariana Arjun Ashley Austin Beatriz Ben Bianca Blake Brandon Brenda Brian Brianna Brooke Caleb
Camila Carlos Carmen Caroline Cassandra Chen Chloe Chris Christine Claire Colin Connor Dana Daniel Danielle Darius David
Deepak Denise Derek Devin Diego Dominic Dylan Eleanor Elena Eli Elijah Elise Emily Emma Eric Erin Esther Ethan Eva Evan
Farah Felix Fiona Frank Gabriel Gavin George Gia Grace Gregory Hannah Hassan Hayley Henry Hiro Hope Ian Imani Isaac Isabel
Ivan Jack Jacob Jade Jamal James Jamie Jana Jared Jasmine Jason Javier Jean Jenna Jennifer Jeremy Jesse Jessica Joanna
Joel John Jonah Jordan Jose Joseph Joy Julia Julian Justin Kai Karen Kate Kavya Keisha Kelly Kevin Kim Kiran Kyle Lara
Laura Lauren Leah Leo Liam Lila Lily Linda Logan Lucas Lucia Luke Lydia Madison Maeve Malik Marco Maria Marcus Mason
Matthew Maya Megan Mei Mia Michael Michelle Miguel Mina Mohamed Monica Nadia Naomi Natalie Nathan Neil Nia Nick Nicole
Noah Nora Olivia Omar Oscar Owen Paige Pablo Patrick Paul Priya Rachel Rafael Rahul Raj Rebecca Rene Rita Robert Rohan
Rosa Ruby Ryan Sabrina Sam Samantha Samir Sandra Sara Sasha Scott Sean Serena Shannon Shira Simone Sofia Sophie Stella
Stephen Steve Sydney Tamara Tanya Taylor Teresa Thomas Tiffany Tim Tina Tobias Tony Tracy Travis Tyler Uma Valerie
Vanessa Victor Vikram Violet Wendy Will Xavier Yara Yuki Zach Zoe""".split()

LAST = """Abbott Adams Aguilar Ahmed Alvarez Anderson Bailey Banerjee Barnes Bell Bennett Bhatt Brooks Brown Bryant Burke
Campbell Carter Castillo Chavez Chen Cho Clark Coleman Collins Cooper Cruz Daniels Davis Dawson Delgado Diaz Dixon
Edwards Ellis Evans Fernandez Fisher Flores Foster Fox Garcia Gibson Gomez Gonzalez Gray Green Griffin Gupta Hall
Hamilton Harris Hayes Henderson Hernandez Hill Howard Huang Hughes Ibrahim Jackson James Jenkins Johnson Jones Kang
Kapoor Kelly Kennedy Khan Kim King Klein Kumar Lam Lee Lewis Li Lin Lopez Lowe Martin Martinez Mason Mendoza Miller
Mitchell Moore Morales Morgan Morris Murphy Nakamura Nelson Nguyen Nichols Novak Okafor Oliver Ortiz Owens Patel
Perez Peterson Phillips Powell Price Quinn Ramirez Ramos Reed Reyes Reynolds Richardson Rivera Roberts Robinson
Rodriguez Rogers Ross Russell Sanchez Sanders Santos Schmidt Scott Shah Sharma Silva Simmons Singh Smith Snyder
Stewart Sullivan Tanaka Taylor Thomas Thompson Torres Tran Turner Vargas Wagner Walker Wallace Wang Ward Watson
Webb White Williams Wilson Wong Wood Wright Yamamoto Young Zhang Zhou Zimmerman""".split()

FREE = ["gmail.com"] * 6 + ["yahoo.com", "icloud.com", "outlook.com", "proton.me", "hotmail.com"]
ACQ_DOMAINS = ["gmail.com", "gmail.com", "yahoo.com", "outlook.com", "icloud.com", "proton.me",
               "fastmail.com", "oaklandcreative.co", "bayareadesign.com", "eastbayhomes.com", "lakemerrittdental.com",
               "northgate-consulting.com", "pacificpt.com"]

COUNTS = {"family": 14, "friend": 70, "corvid": 100, "brightline": 50, "acq": 66}
DOMAIN = {"corvid": "corvidhealth.com", "brightline": "brightlinelogistics.com"}


def h(*parts: str, seed: str = "owed-corpus-1") -> int:
    return int(hashlib.sha256((seed + "|" + "|".join(parts)).encode()).hexdigest()[:12], 16)


def _build() -> dict[str, list[dict]]:
    rng = random.Random(20261213)
    used_names = {RILEY_NAME}
    used_addr = {RILEY_ADDR}
    pools: dict[str, list[dict]] = {k: [] for k in COUNTS}
    for rel, n in COUNTS.items():
        while len(pools[rel]) < n:
            first = rng.choice(FIRST)
            last = rng.choice(LAST)
            if rel == "family" and len(pools[rel]) < 6:
                last = "Park"
            name = f"{first} {last}"
            if name in used_names or first == RILEY_FIRST:
                continue
            fl, ll = first.lower(), last.lower()
            if rel in DOMAIN:
                addr = f"{fl}.{ll}@{DOMAIN[rel]}"
                if addr in used_addr:
                    addr = f"{fl}.{ll}2@{DOMAIN[rel]}"
            else:
                dom = rng.choice(FREE if rel != "acq" else ACQ_DOMAINS)
                style = rng.randrange(4)
                if style == 0:
                    local = f"{fl}.{ll}"
                elif style == 1:
                    local = f"{fl}{ll}{rng.randrange(10, 99)}"
                elif style == 2:
                    local = f"{fl[0]}{ll}"
                else:
                    local = f"{fl}_{ll}"
                addr = f"{local}@{dom}"
            if addr in used_addr:
                continue
            used_names.add(name)
            used_addr.add(addr)
            pools[rel].append({"name": name, "first": first, "last": last, "addr": addr, "rel": rel})
    return pools


POOLS = _build()
ALL = [c for p in POOLS.values() for c in p]

WEIGHTS = {
    "ham": [("family", .08), ("friend", .42), ("acq", .40), ("corvid", .05), ("brightline", .05)],
    "work": [("corvid", .86), ("brightline", .04), ("acq", .10)],
    "conv": [("corvid", .45), ("brightline", .10), ("friend", .25), ("family", .08), ("acq", .12)],
}

REL_KIND = {"family": "personal", "friend": "personal", "acq": "personal", "corvid": "work", "brightline": "work"}


def pick_pool(key: str, group: str) -> str:
    x = (h("pool", group, key) % 10000) / 10000
    acc = 0.0
    for rel, w in WEIGHTS[group]:
        acc += w
        if x < acc:
            return rel
    return WEIGHTS[group][-1][0]


def contact_for(key: str, group: str) -> dict:
    """Same (key, group) always yields the same contact."""
    rel = pick_pool(key, group)
    pool = POOLS[rel]
    return pool[h("who", group, key) % len(pool)]


def family_by_first(first: str):
    for c in POOLS["family"]:
        if c["first"] == first:
            return c
