# Run with: streamlit run analysis.py
#
#[DEPLOY]
# Link: https://manhattan-coffee-inspections-6278qkwtwpjccmlr5yayt3.streamlit.app/
#
# Files, I only put analysis.py and the data folder in the GitHub repo,
# and kept the CSV inside data/ with the exact same name,
# since Streamlit's servers run Linux where capital letters in file names
# matter. The data path is built from the folder this file is in
# (APP_FOLDER), because when I ran it from VS Code it looked in the wrong
# folder. That way it finds the CSV on my computer, on the server, or on
# anyone else's computer.
# Dependencies, I didn't need a requirements.txt. Streamlit Cloud already
# installs Streamlit, and pandas and pydeck get installed along with it. My
# charts use st.bar_chart and st.scatter_chart instead of Matplotlib, so
# nothing else is needed. The repo is public for Streamlit's free hosting.
"""
Name: Landon Hofmeister
CS230: Section 5
Data: Manhattan coffee shop inspection violations
URL: https://manhattan-coffee-inspections-6278qkwtwpjccmlr5yayt3.streamlit.app/

Description: An app for a new Manhattan resident who drinks a lot of
coffee and wants to know which coffee shops near them are clean before
picking a regular spot.

AI used: Claude (Anthropic)
Other references:
CS230 lectures 10, 12, 13, 14, 15, and 17
(https://bi3mer.github.io/lectures/cs230/)
Streamlit docs for st.pydeck_chart, st.stop, st.bar_chart, and
st.scatter_chart (https://docs.streamlit.io)
NYC Health "Letter Grading for Restaurants" page on nyc.gov, for the
A, B, and C score ranges
NYC neighborhood guide, used to map the nta codes to neighborhood names
https://www.nyc.gov/assets/planning/download/pdf/data-maps/nyc-population/map_guide_pop_proj.pdf
"""

import os

import pandas as pd
import pydeck as pdk
import streamlit as st

# Neighborhood codes in the "nta" column mapped to readable names. Done by
# using the PDF in the references to check the AI's work, matching each nta
# code to the actual neighborhood it's in.
NEIGHBORHOODS = {
    "MN01": "Marble Hill-Inwood",
    "MN03": "Central Harlem North",
    "MN04": "Hamilton Heights",
    "MN06": "Manhattanville",
    "MN09": "Morningside Heights",
    "MN11": "Central Harlem South",
    "MN12": "Upper West Side",
    "MN13": "Chelsea-Flatiron-Union Square",
    "MN14": "Lincoln Square",
    "MN15": "Clinton (Hell's Kitchen)",
    "MN17": "Midtown",
    "MN19": "Turtle Bay-East Midtown",
    "MN20": "Murray Hill-Kips Bay",
    "MN21": "Gramercy",
    "MN22": "East Village",
    "MN23": "West Village",
    "MN24": "SoHo-TriBeCa",
    "MN25": "Lower Manhattan",
    "MN27": "Chinatown",
    "MN28": "Lower East Side",
    "MN31": "Lenox Hill-Roosevelt Island",
    "MN32": "Yorkville",
    "MN33": "East Harlem South",
    "MN34": "East Harlem North",
    "MN35": "Washington Heights North",
    "MN36": "Washington Heights South",
    "MN40": "Upper East Side",
    "MN50": "Stuyvesant Town",
    "MN99": "Parks",
}

#[DICT_DRIVEN] REVISE - the AI's code used an if/else on the radio choice to
# pick which column to filter on, and I ended up copying that same if/else a
# second time for the clean shops button. I replaced both with this
# dictionary. Each radio option points to the column it filters on, the
# words used in the messages, and a short note on what it means. The radio
# options, both filters, the message, the button, and the note all read from
# here, so adding another option would only take one more entry.
# Example, picking "Critical violations" gives column = "critical", so the
# filter keeps shops where critical > 0. It also allowed for labels for
# easier UI.
VIOLATION_TYPES = {
    "Critical violations": {
        "column": "critical",
        "words": "critical violations",
        "note": ("Critical violations are the ones most likely to make "
                 "someone sick, like food kept at the wrong temperature, "
                 "unwashed food surfaces, or signs of mice or flies."),
    },
    "Any violation": {
        "column": "violations",
        "words": "violations of any kind",
        "note": ("This includes the less serious violations too, like a "
                 "non-food surface that isn't kept clean."),
    },
}

# Readable names for the table columns, used by show_shops below.
COLUMN_LABELS = {
    "dba": "Shop",
    "neighborhood": "Neighborhood",
    "score": "Score",
    "violations": "Violations",
    "critical": "Critical violations",
}


#[REUSE_FUNC] REVISE - the AI gave me the same st.dataframe code for the
# main table and the clean shops table, with the same column list typed
# twice. I turned it into one function. It picks the columns, renames them
# with COLUMN_LABELS so the user sees "Shop" instead of "dba", sorts them,
# and shows the table. By default it sorts by score with the worst shop on
# top, and I pass ascending=True when I want the cleanest shops on top.
# It's used for the Question 1 table, the clean shops table, and the
# Question 3 table.
def show_shops(data, sort_by="score", ascending=False):
    table = data[list(COLUMN_LABELS.keys())]
    table = table.sort_values(sort_by, ascending=ascending)
    st.dataframe(table.rename(columns=COLUMN_LABELS), hide_index=True)


#[STR_CLEAN] AUGMENT - the dba column is messy. One chain shows up as
# "STARBUCKS", "STARBUCKS COFFEE # 26528", "STARBUCKS (BNY MELLON)" and
# "STARBUCKS - CHARTWELLS", and Dunkin shows up as "DUNKIN'" and "DUNKIN".
# The AI's first version of clean_name cut off the store numbers and notes.
# When I checked the counts, Starbucks was still split into Starbucks,
# Starbucks Coffee, and Starbucks Coffee Company, so I added make_chain
# below to group names that start the same way.
# Example, "STARBUCKS COFFEE # 71892" becomes "Starbucks Coffee", and then
# make_chain turns that into "Starbucks".
def clean_name(name):
    name = name.upper().strip()
    name = name.split("#")[0]  # cuts store numbers like "#49550"
    name = name.split("(")[0]  # cuts notes like "(BNY MELLON)"
    name = name.split(" - ")[0]  # cuts notes like "- CHARTWELLS"
    name = name.strip().rstrip("'")  # "DUNKIN'" becomes "DUNKIN"
    # title() turns "GREGORY'S" into "Gregory'S", so this fixes the 'S
    return name.title().replace("'S", "'s")


# A shop belongs to a chain if its name starts with another shop's whole
# name. This checks the first word, then the first two words, and so on,
# and stops at the first match. Example, "Starbucks Coffee Company" checks
# "Starbucks" first, which is another shop's full name, so it becomes
# "Starbucks". One downside I found, two different shops can share starting
# words, like "Drip" and "Drip Drop Cafe", and they get grouped together.
def make_chain(name):
    name = clean_name(name)
    words = name.split()
    for i in range(1, len(words)):
        start = " ".join(words[:i])
        if start in known_names:
            return start
    return name


# load the data, each row is one violation
#[INPUT_CHECK] AUGMENT - added a try/except around loading the data. The
# app gets run on other computers, so if the data folder isn't next to this
# file, read_csv raises FileNotFoundError and the app would just crash.
# Now it shows a message saying what file is missing and where it should be.
# st.stop() ends the script right there so nothing below tries to use df.
# When I tested it, VS Code ran the app from a different folder, so
# "data/..." pointed to the wrong place. APP_FOLDER is the folder this file
# is in, so the data path works no matter where the app is started from.
APP_FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(APP_FOLDER, "data",
                         "manhattan_coffee_shop_violations.csv")
try:
    df = pd.read_csv(DATA_PATH)
except FileNotFoundError:
    st.error(f"Couldn't find the data file at {DATA_PATH}. Make sure the "
             "data folder is in the same folder as this app.")
    st.stop()

# Immediately rids of any shops without a location (lat, long) since
# these wouldn't be able to map with a filter. I ran into the issue of some
# still showing up and realized some had "0" as the location, hence why
# those are dropped as well.
df = df.dropna(subset=["latitude", "longitude", "nta"])
df = df[df["latitude"] > 0]

# Add True/False columns to say yes violation, or no violation.
# also helps since T/F is binary to then count easily
df["violation"] = df["violation_code"].notna()
df["critical"] = df["critical_flag"] == "Critical"

# Count violations and critical violations
counts = df.pivot_table(index="camis", values=["violation", "critical"],
                        aggfunc="sum")


# keeps one row for each shop ID
shops = df.drop_duplicates(subset="camis").set_index("camis")
shops = shops[["dba", "nta", "latitude", "longitude", "score"]]
# mapping the counts to each shop, they line up by shop ID
shops["violations"] = counts["violation"]
shops["critical"] = counts["critical"]
# attach the neighborhood name
shops["neighborhood"] = shops["nta"].map(NEIGHBORHOODS)

# every cleaned name, so make_chain can check if a longer name starts with
# another shop's name
known_names = set(shops["dba"].apply(clean_name))
shops["chain"] = shops["dba"].apply(make_chain)

# neighborhood names in ABC order, used by the sidebar and Question 3
hood_options = sorted(shops["neighborhood"].unique())

st.title("Manhattan Coffee Shop Inspections")
st.write("See which coffee shops had problems at their most recent NYC "
         "health inspection. A higher score means more violations.")

with st.sidebar:
    st.header("Filters")
    picked = st.multiselect("Neighborhoods", hood_options,
                            default=["Midtown", "West Village"])
    kind = st.radio("Show shops with", list(VIOLATION_TYPES.keys()))
    st.write(VIOLATION_TYPES[kind]["note"])

# Question 1: which shops in my neighborhoods had violations?
st.header("Which shops in your neighborhoods had violations?")


# isin keeps the shops in the neighborhoods the user picked. That gets its
# own name so the filter below doesn't overwrite it, since the clean shops
# button needs the shops with zero violations too.
shop_in_area = shops[shops["neighborhood"].isin(picked)]
column = VIOLATION_TYPES[kind]["column"]
words = VIOLATION_TYPES[kind]["words"]
shown = shop_in_area[shop_in_area[column] > 0]

#[INPUT_CHECK] AUGMENT - the AI's code only filtered the shops, so picking
# nothing showed 0 shops, nan for the worst score, and an empty map. I added
# these checks. If nothing is picked, the app asks for a neighborhood. If a
# neighborhood is picked but nothing matches, that means no shop there had
# that kind of violation, which is good news for the user, so it says that
# and gives a button to see those clean shops sorted lowest score first.
if len(picked) == 0:
    st.warning("Please pick at least one neighborhood.")
elif len(shown) == 0:
    st.write(f"None of the shops in your neighborhoods had {words} at "
             "their last inspection.")
    if st.button(f"Show the shops with no {words}"):
        clean = shop_in_area[shop_in_area[column] == 0]
        show_shops(clean, ascending=True)
else:
    #[MANUAL_CALC] AUGMENT - the AI's metric just used .max(). I wrote my
    # own loop to find the worst (highest) score in the shops being shown,
    # then check it against pandas .max(). Shops with no score are skipped,
    # the same way .max() skips missing values.
    # Example, scores [12, nan, 41, 7] makes worst go None, 12, 12, 41, 41.
    worst = None
    for score in shown["score"]:
        if pd.isna(score):
            continue  # no score, so skip it
        if worst is None or score > worst:
            worst = score
    # comparing my loop with pandas, both should be the same number
    same = worst == shown["score"].max()

    left, right = st.columns(2)  # split into two side-by-side
    with left:
        st.metric("Shops", len(shown))
    with right:
        if worst is None:
            st.metric("Worst score", "No score")
        else:
            st.metric("Worst score", int(worst))
    st.write(f"Worst score check, my loop matches pandas .max(): {same}")

    # Map setup based on the ScatterplotLayer example in the Streamlit docs
    st.pydeck_chart(
        pdk.Deck(
            map_style=None,
            initial_view_state=pdk.ViewState(
                latitude=40.758,
                longitude=-73.985,
                zoom=12,
            ),
            layers=[
                pdk.Layer(
                    "ScatterplotLayer",
                    data=shown,
                    get_position="[longitude, latitude]",
                    get_color="[200, 30, 0, 160]",
                    get_radius=40,
                    pickable=True,
                ),
            ],
            tooltip={"text": ("{dba}\nScore: {score}\n"
                              "Violations: {violations} "
                              "({critical} critical)")},
        )
    )

    show_shops(shown)

# Question 2: which chains have the most violations per shop?
st.header("Which coffee chains have the most violations per shop?")
st.write("This compares chains across all of Manhattan, not just the "
         "neighborhoods you picked. A chain here is any name with 2 or more "
         "shops. It uses the same choice as the sidebar, so right now it's "
         f"counting {words}.")

shops_per_chain = shops["chain"].value_counts()

#[LIST_COMP] IDENTIFY & EXPLAIN - the AI wrote this to build the chain
# choices for the multiselect. shops_per_chain has each chain name and how
# many shops it has, biggest first. The list comprehension goes through each
# (chain, count) pair and keeps the chain name only if it has 2 or more
# shops, since one shop isn't really a chain.
# Example, {"Starbucks": 151, "Blank Street": 30, "Abraco": 1} becomes
# ["Starbucks", "Blank Street"]
chain_options = [chain for chain, count in shops_per_chain.items()
                 if count >= 2]

picked_chains = st.multiselect("Chains to compare", chain_options,
                               default=chain_options[:5])

if len(picked_chains) == 0:
    st.warning("Pick at least one chain to compare.")
else:
    # one row per chain, adding up the violations for the picked column
    chain_table = shops[shops["chain"].isin(picked_chains)].pivot_table(
        index="chain", values=column, aggfunc="sum")
    # shops_per_chain lines up with chain_table by chain name
    chain_table["shops"] = shops_per_chain
    chain_table["per shop"] = (chain_table[column]
                               / chain_table["shops"]).round(2)
    chain_table = chain_table.sort_values("per shop", ascending=False)

    st.bar_chart(chain_table, y="per shop", x_label="Chain",
                 y_label=f"{words.capitalize()} per shop",
                 color="#b03a2e")
    st.write("Chains with only a few shops can swing a lot, since one bad "
             "inspection moves their average more. Check how many shops a "
             "chain has before reading too much into a high number.")
    st.dataframe(chain_table)

# Question 3: which shops in one neighborhood scored at or under a limit?
st.header("Which shops in a neighborhood scored at or under your limit?")
st.write("NYC turns the inspection score into a letter grade. 0 to 13 "
         "points is an A, 14 to 27 is a B, and 28 or more is a C, so lower "
         "is better. The slider starts at 13, the highest score that still "
         "gets an A.")

hood = st.selectbox("Neighborhood", hood_options,
                    index=hood_options.index("Midtown"))
max_score = st.slider("Highest score you'd accept", 0,
                      int(shops["score"].max()), 13)

in_hood = shops[shops["neighborhood"] == hood]
# shops with no score had an administrative inspection, not a health one,
# so they can't be compared to the slider
scored = in_hood[in_hood["score"].notna()]
passing = scored[scored["score"] <= max_score]

st.write(f"{len(passing)} of {len(scored)} scored shops in {hood} got "
         f"{max_score} points or less.")
no_score = len(in_hood) - len(scored)
if no_score > 0:
    st.write(f"{no_score} shops in {hood} aren't counted because they have "
             "no score. Their inspection was an administrative check, like "
             "posted signs or calorie labels, not a health inspection.")

if len(passing) == 0:
    st.warning(f"No shops in {hood} scored {max_score} or less. Try "
               "moving the slider up.")
else:
    show_shops(passing, ascending=True)

if len(scored) > 0:
    # label each shop as at or under the user's limit, or over it, so the
    # chart can color the dots and show a legend
    results = []
    for score in scored["score"]:
        if score <= max_score:
            results.append("At or under")
        else:
            results.append("Over")
    # one dot per shop
    chart_data = pd.DataFrame({
        "Score": scored["score"],
        "Violations": scored["violations"],
        "Compared to your limit": results,
    })
    st.scatter_chart(chart_data, x="Score", y="Violations",
                     color="Compared to your limit", size=60,
                     x_label="Inspection score (points, lower is better)",
                     y_label="Violations at last inspection")
