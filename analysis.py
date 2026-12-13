# Run with: streamlit run analysis.py
#
#[DEPLOY]
# Link: https://manhattan-coffee-inspections-6278qkwtwpjccmlr5yayt3.streamlit.app/
#
# Files, I only put analysis.py and the data folder in the GitHub repo, and
# kept the CSV inside data/ with the exact same name, since Streamlit's
# servers run Linux where capital letters in file names matter. Ive used
# Linux before, so I knew folder structure and exact paths matter a lot
# there. The data path is built from the folder this file is in
# (APP_FOLDER, see the INPUT_CHECK note further down), so it finds the CSV
# on my computer, on the server, or on anyone elses computer.
# Dependencies, I didnt need a requirements.txt. Streamlit Cloud already
# installs Streamlit, and pandas and pydeck get installed along with it,
# according to their website. My charts use st.bar_chart, not Matplotlib,
# so nothing else is needed. The repo is public for Streamlit's free hosting.
"""
Name: Landon Hofmeister
CS230: Section 5
Data: Manhattan coffee shop inspection violations, from the NYC Department
of Health (DOHMH) New York City Restaurant Inspection Results on NYC Open
Data, filtered to Manhattan coffee shops
URL: https://manhattan-coffee-inspections-6278qkwtwpjccmlr5yayt3.streamlit.app/

Description: An app for a new Manhattan resident who drinks a lot of
coffee and wants to know which coffee shops near them are clean before
picking a regular spot. It answers three questions. Which shops in my
neighborhoods had violations, which coffee chains have the most
violations per shop, and which shops in one neighborhood scored at or
under a score I pick.

AI used: Claude (Anthropic) one feature at a time, and Gemini (Google) to
try a select all option I didn't keep. Before submitting, I had Claude grade
the whole project in a separate chat, and the bugs it found are noted where
I fixed them. I tested all of it myself and checked the numbers in Excel.
Other references:
CS230 lectures 5, 6, 7, 10, 11, 12, 13, 14, 15, and 17
(https://bi3mer.github.io/lectures/cs230/)
Streamlit docs (https://docs.streamlit.io) for st.pydeck_chart, st.stop,
the label and color options on st.bar_chart, and hide_index on
st.dataframe
Python docs for os.path.dirname and os.path.abspath
NYC Health "Letter Grading for Restaurants" page on nyc.gov, for the
A, B, and C score ranges
NYC neighborhood guide, used to map the nta codes to neighborhood names
https://www.nyc.gov/assets/planning/download/pdf/data-maps/nyc-population/map_guide_pop_proj.pdf
"""

import os

import pandas as pd
import pydeck as pdk
import streamlit as st

# The data only has nta codes like "MN17" for the neighborhood, which mean
# nothing to a user. The AI gave me this dictionary to turn the codes into
# names. I didnt just trust it, I checked each code against the NYC
# neighborhood guide PDF in my references to make sure every code matched
# the right neighborhood. Its used with .map() further down.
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

#[DICT_DRIVEN] IDENTIFY & EXPLAIN - the AI's first version used an if/else on
# the radio choice to pick which column to filter on. When I built the clean
# shops button I ended up copying that same if/else a second time, which
# meant if I changed one I had to remember to change the other. When I asked
# how to get rid of the copy, AI wrote this one dictionary to replace both,
# and I kept it. Each radio option is a key, and its value is
# another dictionary, like the student records in lecture 13, that holds
#   column, the column in shops to filter on
#   words, how the option reads inside a sentence
#   note, a short explanation shown under the radio
# The radio options, the sidebar note, both filters, the empty message, the
# button, and the Question 2 chart all read from here, so adding another
# option would only take one more entry.
# Example, picking "Critical violations" means
# VIOLATION_TYPES["Critical violations"]["column"] is "critical", so the
# filter keeps shops where critical > 0.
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
                 "non-food surface that isn't kept clean, and paperwork "
                 "ones like not posting calorie information."),
    },
}

# Readable names for the table columns. The real column names like "dba"
# (doing business as, which is the shops name) dont mean anything to a
# user, so show_shops uses this to rename them.
COLUMN_LABELS = {
    "dba": "Shop",
    "neighborhood": "Neighborhood",
    "score": "Score",
    "violations": "Violations",
    "critical": "Critical violations",
}


#[REUSE_FUNC] IDENTIFY & EXPLAIN - the AI's table code was one long
# st.dataframe line, and I copied it for the clean shops table, so the same
# column list was typed out twice with only the sort order different. When
# I asked how to get rid of the copy, AI turned it into this one function,
# so all the tables look the same and theres one place to change it. It
# picks the columns, sorts them, renames them with COLUMN_LABELS so
# the user sees "Shop" instead of "dba", and shows the table.
# Default parameters are sort_by="score" and ascending=False, so by default
# the worst score is on top. When I want the cleanest shops on top I just
# pass ascending=True.
# Used 3 times, the Question 1 table, the clean shops table, and the
# Question 3 table.
# hide_index=True hides the shop ID numbers (camis), which mean nothing to a
# user. Its an option from the st.dataframe docs.
# Example, say data has two shops, INERRO with a score of 82 and JOE COFFEE
# COMPANY with a score of 4. show_shops(data, ascending=True) goes,
#   data[...] keeps only dba, neighborhood, score, violations, critical
#   sort_values("score", ascending=True) puts 4 before 82, so JOE COFFEE
#   COMPANY is on top
#   rename changes the headers to Shop, Neighborhood, Score, Violations,
#   and Critical violations, and st.dataframe shows it
# With the default ascending=False it flips, and INERRO with 82 is on top.
def show_shops(data, sort_by="score", ascending=False):
    table = data[list(COLUMN_LABELS.keys())]  # just the 5 columns I want
    table = table.sort_values(sort_by, ascending=ascending)
    st.dataframe(table.rename(columns=COLUMN_LABELS), hide_index=True)


#[STR_CLEAN] REVISE - the dba column (the shop name) is messy. The same
# chain shows up as "STARBUCKS", "STARBUCKS COFFEE # 26528",
# "STARBUCKS (BNY MELLON)", and "STARBUCKS - CHARTWELLS", Dunkin shows up
# as "DUNKIN", "DUNKIN'", and "DUNKIN' DONUTS", and Gregorys shows up as
# both "GREGORY'S COFFEE" and "GREGORYS COFFEE". I asked AI to clean the
# names so I could compare chains for Question 2. When I checked the counts
# Starbucks was still split into Starbucks with 111 shops, Starbucks Coffee
# with 32, and Starbucks Coffee Company with 3. I noticed they all start
# with Starbucks, so I had AI write make_chain below, and Starbucks went to
# 151. Then when I had Claude grade my app in a separate chat, it found 3
# Dunkin shops still split off, because rstrip only took a ' off the end,
# and in "DUNKIN' DONUTS" its in the middle. I patched that with one more
# replace line, but by then the function had three special cases just for
# apostrophes, so I rewrote it myself in a simpler way.
#
# The version I rewrote, the AIs with my patch marked, kept here so you can
# compare,
# def clean_name(name):
#     name = name.upper().strip()
#     name = name.split("#")[0]
#     name = name.split("(")[0]
#     name = name.split(" - ")[0]
#     name = name.replace("' ", " ")  # my Dunkin patch
#     name = name.strip().rstrip("'")
#     return name.title().replace("'S", "'s")
#
# Why mine is simpler,
#   the loop runs the same split for each mark instead of three copied
#   lines, so a new mark would just be one more item in the list
#   taking out every apostrophe replaces the three special cases, the
#   rstrip for a ' at the end, my replace for a ' in the middle, and the
#   'S fix after title()
#   one strip at the end cleans both ends, instead of stripping twice
# It went from 7 lines with 3 special cases to 5 lines with none. The
# trade off is chain names lose their apostrophe, so it shows "Gregorys
# Coffee", but now GREGORY'S and GREGORYS count as one chain, 16 shops
# instead of 15, which I think matters more for comparing chains.
#
# Step by step for "STARBUCKS COFFEE # 71892",
#   upper, "STARBUCKS COFFEE # 71892"
#   loop, split on "#" keeps "STARBUCKS COFFEE ", then "(" and " - " dont
#   change it since it has neither
#   replace, no apostrophe so no change
#   strip and title, "Starbucks Coffee"
# and then make_chain turns "Starbucks Coffee" into "Starbucks".
# "DUNKIN' DONUTS" becomes "Dunkin Donuts" and then "Dunkin", and
# "GREGORY'S COFFEE" becomes "Gregorys Coffee", same as "GREGORYS COFFEE".
def clean_name(name):
    name = name.upper()  # same case so names can be compared
    # cut off store numbers, notes in (), and anything after " - "
    for mark in ["#", "(", " - "]:
        name = name.split(mark)[0]  # keep the part before the mark
    name = name.replace("'", "")  # DUNKIN' and GREGORY'S lose the '
    return name.strip().title()  # one strip for both ends, then title


# make_chain came from my idea that they all start with Starbucks, and AI
# wrote the code for it. A shop belongs to a chain if its name starts with
# another shops whole name. It splits the name into words and
# checks the first word, then the first two words, and so on, and stops at
# the first one that is another shops full name, so it always picks the
# shortest match. known_names is the set of every cleaned name, built
# further down, and checking "in" a set is the same as lecture 13.
# Example, "Starbucks Coffee Company" has the words
# ["Starbucks", "Coffee", "Company"]. When i is 1 it checks "Starbucks",
# which is in known_names, so it returns "Starbucks".
# If nothing matches it just returns the cleaned name, so one off shops
# stay as they are.
# One downside, two different shops can share starting words, like
# "Drip" and "Drip Drop Cafe", and they get grouped together. Its rare so I
# left it, but its worth knowing.
def make_chain(name):
    name = clean_name(name)
    name_words = name.split()
    # range starts at 1 and stops before len(name_words), so it never
    # checks the full name against itself
    for i in range(1, len(name_words)):
        start = " ".join(name_words[:i])  # first i words joined back up
        if start in known_names:
            return start
    return name


# load the data, each row in the CSV is one violation, not one shop
#[INPUT_CHECK] AUGMENT - part 1 of 2, AI wrote this part and part 2 further
# down is what I added. The AI's version first just did pd.read_csv.
# The app gets run on other computers, so if the data folder isnt next to
# this file, read_csv raises FileNotFoundError and the whole app crashes
# with a red error. I asked AI to wrap it in try/except like lecture 10 so
# it shows a message saying what file is missing and where it should be. It
# uses FileNotFoundError and not a bare except so it only catches the
# missing file problem. st.stop() ends the script right there so nothing
# below tries to use df, which would cause a second error. AI used st.stop,
# and I read about it in the Streamlit docs.
# When I tested it, I ran it from VS Code without opening the project
# folder, and "data/..." pointed into VS Code's own folder, so the file
# wasnt found. I put that into AI and it told me this is how it would be
# handled, build the path from the folder this file is in. I looked up
# os.path.dirname and os.path.abspath to understand it, and it was familiar
# since Ive used Linux, where file paths and folder structure matter a lot.
# __file__ is the path to this file, abspath makes it a full path, and
# dirname takes off the file name so just the folder is left. Then
# os.path.join adds "data" and the file name like in lecture 11.
APP_FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(APP_FOLDER, "data",
                         "manhattan_coffee_shop_violations.csv")
try:
    df = pd.read_csv(DATA_PATH)
except FileNotFoundError:
    st.error(f"Couldn't find the data file at {DATA_PATH}. Make sure the "
             "data folder is in the same folder as this app.")
    st.stop()

# Drop any rows without a location (latitude, longitude) or neighborhood
# code, since those cant go on the map or be filtered by neighborhood. I ran
# into the issue of some still showing up and realized some had 0 as the
# location instead of being blank, so those get dropped too.
df = df.dropna(subset=["latitude", "longitude", "nta"])
df = df[df["latitude"] > 0]

# Add True/False columns for if a row has a violation and if its critical.
# True counts as 1 and False as 0, so adding them up gives a count.
df["violation"] = df["violation_code"].notna()
df["critical"] = df["critical_flag"] == "Critical"

# Count violations and critical violations for each shop. pivot_table makes
# one row per shop ID (camis) and sums the True/False columns, which counts
# the Trues. The AI first did this with groupby, and I had it redone with
# pivot_table since thats what lecture 17 uses (dev log entry 1).
counts = df.pivot_table(index="camis", values=["violation", "critical"],
                        aggfunc="sum")

# keep one row for each shop ID for its name and location. The score gets
# fixed below, since a shops rows dont always have the same score.
shops = df.drop_duplicates(subset="camis").set_index("camis")
shops = shops[["dba", "nta", "latitude", "longitude", "score"]]
# add the counts to each shop. Both use the shop ID as the index, so pandas
# lines them up by ID, not by row order
shops["violations"] = counts["violation"]
shops["critical"] = counts["critical"]
# Claude found this when I had it grade my app in a separate chat, and I
# wrote the fix with pivot_table. Some shops had a health inspection and an
# admin check on the same day. drop_duplicates kept whichever row came
# first, and if that was the admin row the score was blank. max skips
# blanks, so this gets the real score.
scores = df.pivot_table(index="camis", values="score", aggfunc="max")
shops["score"] = scores["score"]
# turn the nta code into a neighborhood name with the dictionary at the top
shops["neighborhood"] = shops["nta"].map(NEIGHBORHOODS)

# every cleaned name as a set, so make_chain can check if a longer name
# starts with another shops name. .apply runs the function on every name
# like in lecture 15.
known_names = set(shops["dba"].apply(clean_name))
shops["chain"] = shops["dba"].apply(make_chain)

# neighborhood names in ABC order, used by the sidebar and Question 3
hood_options = sorted(shops["neighborhood"].unique())

st.title("Manhattan Coffee Shop Inspections")  # first thing on the page
st.write("This app is for someone new to Manhattan picking a regular coffee "
         "shop. It uses each shop's most recent NYC health inspection to "
         "show which ones are clean. A higher inspection score means more "
         "violations, so lower is better.")

# The sidebar holds the filters for Question 1. The radio also changes what
# Question 2 counts.
with st.sidebar:
    st.header("Filters")
    picked = st.multiselect("Neighborhoods", hood_options,
                            default=["Midtown", "West Village"])
    # list(VIOLATION_TYPES.keys()) gives the two option names, so the radio
    # options come straight from the dictionary
    kind = st.radio("Show shops with", list(VIOLATION_TYPES.keys()))
    st.write(VIOLATION_TYPES[kind]["note"])  # explains the picked option

# Question 1 - which shops in my neighborhoods had violations?
st.header("Which shops in your neighborhoods had violations?")

# isin keeps only the shops in the neighborhoods the user picked. That gets
# its own name, shop_in_area, because the next filter used to overwrite it
# and the clean shops button needs the shops with zero violations too (dev
# log entry 2).
shop_in_area = shops[shops["neighborhood"].isin(picked)]
# pull the column and the wording for the picked option from the dictionary
column = VIOLATION_TYPES[kind]["column"]
words = VIOLATION_TYPES[kind]["words"]
# keep the shops with at least one violation of the picked kind
shown = shop_in_area[shop_in_area[column] > 0]

#[INPUT_CHECK] AUGMENT - part 2 of 2, the part I wrote myself. The AI's code
# only filtered the shops, so picking no neighborhoods showed 0 shops, nan
# for the worst score, and an empty map with no explanation. I added these
# checks to extend it. If nothing is picked, the app
# asks for a neighborhood. If a neighborhood is picked but nothing matches,
# like Manhattanville with Critical on, that means no shop there had that
# kind of violation. Thats good news for my user, so it says that and gives
# a button to see those clean shops, lowest score first.
# At first I had one check, len(shown) == 0, with one message telling the
# user to pick a neighborhood, which was wrong when they already had. These
# are two different cases so they get two different checks. I also first
# wrote the first check as len(shown) == 0 and len(picked) == 0, then
# realized if picked is empty shown is always empty, so I cut it down.
if len(picked) == 0:
    st.warning("Please pick at least one neighborhood.")
elif len(shown) == 0:
    st.write(f"None of the shops in your neighborhoods had {words} at "
             "their last inspection.")
    # st.button is only True on the run right after the click (lecture 14)
    if st.button(f"Show the shops with no {words}"):
        # same filter as above but == 0, so it keeps the clean shops
        clean = shop_in_area[shop_in_area[column] == 0]
        show_shops(clean, ascending=True)  # cleanest first
else:
    #[MANUAL_CALC] IDENTIFY & EXPLAIN - the AI's metric first just used
    # shown["score"].max(). I asked AI to find it with a loop instead and
    # compare it to .max(), and it wrote this loop. It finds the worst
    # (highest) score in the shops being shown. worst starts as None so the
    # first real score becomes the starting point. Shops with no score (nan)
    # get skipped with continue, the same way .max() skips missing values.
    # It first printed the check on the page, I took that off since a coffee
    # drinker doesnt need it, so now it only shows a warning if they dont
    # match.
    # Example, scores [12, nan, 41, 7] makes worst 12, then it skips nan,
    # then worst becomes 41, then stays 41 since 7 is smaller.
    worst = None
    for score in shown["score"]:
        if pd.isna(score):
            continue  # no score, so skip it
        if worst is None or score > worst:
            worst = score
    # comparing my loop with pandas, they should be the same number
    if worst is not None and worst != shown["score"].max():
        st.warning("My worst score loop doesn't match pandas .max().")

    left, right = st.columns(2)  # two metrics side by side
    with left:
        st.metric("Shops", len(shown))
    with right:
        if worst is None:
            st.metric("Worst score", "No score")
        else:
            st.metric("Worst score", int(worst))  # 82.0 shows as 82

    # The AI built this map from the ScatterplotLayer example in the
    # st.pydeck_chart docs, since the lectures dont cover maps like this.
    # When I had Claude grade my app in a separate chat, it pointed out that
    # picking Inwood put every dot off screen and the dots were tiny, so now
    # the map starts at the middle of the shops being shown and the dots
    # never get smaller than 4 pixels.
    st.pydeck_chart(
        pdk.Deck(
            # None lets Streamlit use its default map background
            map_style=None,
            # where the map starts, .mean() is the average latitude and
            # longitude of the shops shown, so its the middle of them, and
            # zoom 12 is close enough to see the neighborhoods. One downside,
            # if the neighborhoods are far apart, like Inwood and Lower
            # Manhattan, some shops start off screen and you have to zoom
            # out with the minus button.
            initial_view_state=pdk.ViewState(
                latitude=shown["latitude"].mean(),
                longitude=shown["longitude"].mean(),
                zoom=12,
            ),
            layers=[
                # one dot per row of shown, missing scores say No score
                pdk.Layer(
                    "ScatterplotLayer",
                    data=shown.fillna({"score": "No score"}),
                    # pydeck wants longitude first, then latitude
                    get_position="[longitude, latitude]",
                    # red, and 160 out of 255 makes the dots a little see
                    # through when they overlap
                    get_color="[200, 30, 0, 160]",
                    get_radius=40,  # dot size in meters
                    radius_min_pixels=4,  # but never smaller than 4 pixels
                    pickable=True,  # lets you hover a dot for the tooltip
                ),
            ],
            # hover text, the {} parts pull from each shops columns
            tooltip={"text": ("{dba}\nScore: {score}\n"
                              "Violations: {violations} "
                              "({critical} critical)")},
        )
    )

    # the table under the map, worst score on top by default
    show_shops(shown)
    # my user wants clean shops, so say how many were clean and where to look
    clean_count = len(shop_in_area) - len(shown)
    st.write(f"{clean_count} shops in your neighborhoods had no {words}. "
             "Question 3 lists the cleanest shops in a neighborhood.")

# Question 2 - which chains have the most violations per shop?
st.header("Which coffee chains have the most violations per shop?")
st.write("This compares chains across all of Manhattan, not just the "
         "neighborhoods you picked. A chain here is any name with 2 or more "
         "shops. It uses the same choice as the sidebar, so right now it's "
         f"counting {words}.")

# how many shops each chain has, biggest first. value_counts is from
# lecture 15.
shops_per_chain = shops["chain"].value_counts()

#[LIST_COMP] IDENTIFY & EXPLAIN - the AI wrote this to build the chain
# choices for the multiselect. I had it use .items() so its the same shape
# as the list comprehension example in the assignment. shops_per_chain has
# each chain name and how many shops it has. .items() gives each
# (chain, count) pair, and the if keeps the chain name if it has 2+ shops,
# since one shop isnt really a chain. shops_per_chain is already biggest
# first, so chain_options[:6] below gives the 6 biggest chains as the
# default. Its 6 and not 5 because Gregorys Coffee and Blue Bottle Coffee
# are tied at 16 shops, and with 5 one of them would get cut depending on
# how pandas orders a tie.
# Example, {"Starbucks": 151, "Blank Street": 30, "Abraco": 1} becomes
# ["Starbucks", "Blank Street"]
chain_options = [chain for chain, count in shops_per_chain.items()
                 if count >= 2]

picked_chains = st.multiselect("Chains to compare", chain_options,
                               default=chain_options[:6])

if len(picked_chains) == 0:  # no chains picked, so no chart
    st.warning("Pick at least one chain to compare.")
else:
    # one row per chain, adding up the picked column for every shop in the
    # chain. column comes from VIOLATION_TYPES, so this follows the radio.
    chain_table = shops[shops["chain"].isin(picked_chains)].pivot_table(
        index="chain", values=column, aggfunc="sum")
    # shops_per_chain and chain_table both use the chain name as the index,
    # so pandas lines the shop counts up with the right chain
    chain_table["shops"] = shops_per_chain
    # violations per shop, so a big chain like Starbucks isnt the worst just
    # because it has more shops. Example, Blank Street has 31 critical
    # violations across 30 shops, so 31 / 30 rounds to 1.03.
    chain_table["per shop"] = (chain_table[column]
                               / chain_table["shops"]).round(2)
    chain_table = chain_table.sort_values("per shop", ascending=False)

    # st.bar_chart doesnt take a title, so the subheader works as one. The
    # x_label, y_label, and color options are from the st.bar_chart docs.
    # The y label changes with the radio through words.
    st.subheader(f"{words.capitalize()} per shop, by chain")
    st.bar_chart(chain_table, y="per shop", x_label="Chain",
                 y_label=f"{words.capitalize()} per shop",
                 color="#b03a2e")
    st.write("The bars are in ABC order, and the table below is sorted from "
             "highest to lowest. Chains with only a few shops can swing a "
             "lot, since one bad inspection moves their average more. Check "
             "how many shops a chain has before reading too much into a high "
             "number.")
    # readable column names for the table, column is "critical" or
    # "violations" depending on the radio. The chain names are the index,
    # so rename_axis is what changes that header from chain to Chain.
    st.dataframe(chain_table.rename(columns={column: words.capitalize(),
                                             "shops": "Shops",
                                             "per shop": "Per shop"})
                 .rename_axis("Chain"))

# Question 3 - which shops in one neighborhood scored at or under a limit?
st.header("Which shops in a neighborhood scored at or under your limit?")
st.write("NYC turns the inspection score into a letter grade. 0 to 13 "
         "points is an A, 14 to 27 is a B, and 28 or more is a C, so lower "
         "is better. The slider starts at 13, the highest score that still "
         "gets an A.")

# the selectbox starts on Midtown, .index finds where Midtown is in the list
hood = st.selectbox("Neighborhood", hood_options,
                    index=hood_options.index("Midtown"))
# the slider goes from 0 to the highest score in the data and starts at 13
max_score = st.slider("Highest score you'd accept", 0,
                      int(shops["score"].max()), 13)

in_hood = shops[shops["neighborhood"] == hood]
# shops with no score had an administrative inspection, not a health one,
# so they cant be compared to the slider. notna keeps the ones with a score.
scored = in_hood[in_hood["score"].notna()]
passing = scored[scored["score"] <= max_score]

st.write(f"{len(passing)} of {len(scored)} scored shops in {hood} got "
         f"{max_score} points or less.")

# Count how many scored shops in the neighborhood fall in each score range,
# using the NYC grade cutoffs, so the user can see how the area does
# overall before picking a shop. Each score adds 1 to its range in the
# dictionary.
# Example, scores [4, 20, 13, 35] gives A range 2, B range 1, C range 1.
grade_counts = {"A range (0-13)": 0, "B range (14-27)": 0,
                "C range (28+)": 0}
for score in scored["score"]:
    if score <= 13:
        grade_counts["A range (0-13)"] += 1
    elif score <= 27:
        grade_counts["B range (14-27)"] += 1
    else:
        grade_counts["C range (28+)"] += 1
# turn the dictionary into a table so st.bar_chart can draw it
grade_table = pd.DataFrame({"Score range": list(grade_counts.keys()),
                            "Shops": list(grade_counts.values())})
if len(scored) > 0:
    st.subheader(f"Shops in {hood} by score range")
    st.bar_chart(grade_table, x="Score range", y="Shops",
                 x_label="Score range (inspection points)",
                 y_label="Number of shops", color="#2e7d32")

no_score = len(in_hood) - len(scored)  # shops left out for having no score
if no_score > 0:
    st.write(f"{no_score} shops in {hood} aren't counted because they have "
             "no score. Their inspection was an administrative check, like "
             "posted signs or calorie labels, not a health inspection.")

# the shops at or under the limit, cleanest first
if len(passing) == 0:
    st.warning(f"No shops in {hood} scored {max_score} or less. Try "
               "moving the slider up.")
else:
    show_shops(passing, ascending=True)
