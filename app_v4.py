"""
Name:       Shahe Charkoudian
CS230:      Section 5
Data:       power_plants_6_countries.csv, a six-country extract of the World Resources Institute Global Power Plant Database
URL:        https://cs230vsharkiebentley-avkmgvqbk2hycp8nr5wjqh.streamlit.app/
Description:
This app is for a site-selection analyst at a data-center developer who
is comparing Brazil, Canada, France, Germany, India and the United Kingdom
as places to build an AI data center. It answers three questions:
  1. How is a country's listed generating capacity split across fuel
     types, and what share is renewable?
  2. Where are the plants of one fuel type, above a chosen size?
  3. How hard do one fuel type's plants run in each country, measured by
     the median estimated capacity factor?

LLM Used: Claude
"""
#[DEPLOY]
# Link: https://cs230vsharkiebentley-avkmgvqbk2hycp8nr5wjqh.streamlit.app/
#
# Files: the CSV sits in a folder named data (all lowercase) next to
# app.py, and DATA_PATH builds the path with os.path.join, so the same
# code finds it on my Windows laptop and on Streamlit Cloud's Linux
# server, where "Data" and "data" would be two different folders.

import os

import matplotlib.pyplot as plt
import pandas as pd
import pydeck as pdk
import streamlit as st

DATA_PATH = os.path.join("data", "power_plants_6_countries.csv")

# The columns the app uses. Everything else in the file is dropped.
COLUMNS = ["country_long", "name", "capacity_mw", "latitude", "longitude","primary_fuel", "owner", "estimated_generation_gwh_2017"]

# One MW running every hour of a year (365 x 24 = 8,760 hours) makes
# 8,760 MWh, which is 8.76 GWh.
GWH_PER_MW_YEAR = 8.76

#[DICT_DRIVEN] AUGMENT
# FUELS drives the whole app: fuel_group() reads "renewable" to split the
# Question 1 bars, every page builds its fuel choices from the keys, and
# "color" sets the map dots and the Question 3 bars, so each fuel keeps
# one color ([red, green, blue]) on every page.
# Example: picking Nuclear on the map shows "About nuclear: Low-carbon
# and built to run around the clock." under the map.
FUELS = {
    "Solar": {"renewable": True, "color": [244, 180, 0]},
    "Wind": {"renewable": True, "color": [66, 133, 244]},
    "Hydro": {"renewable": True, "color": [0, 172, 193]},
    "Biomass": {"renewable": True, "color": [124, 179, 66]},
    "Geothermal": {"renewable": True, "color": [141, 110, 99]},
    "Wave and Tidal": {"renewable": True, "color": [57, 73, 171]},
    "Nuclear": {"renewable": False, "color": [142, 36, 170]},
    "Gas": {"renewable": False, "color": [251, 140, 0]},
    "Coal": {"renewable": False, "color": [66, 66, 66]},
    "Oil": {"renewable": False, "color": [121, 85, 72]},
    "Waste": {"renewable": False, "color": [158, 157, 36]},
    "Storage": {"renewable": False, "color": [0, 137, 123]},
    "Cogeneration": {"renewable": False, "color": [229, 57, 53]},
    "Other": {"renewable": False, "color": [158, 158, 158]},
}

# Radius in screen pixels of the largest plant's dot on the map.
MAX_DOT_PIXELS = 15

# Bar colors for the two groups in the Question 1 chart.
GROUP_COLORS = {"Not renewable": "#9e9e9e", "Renewable": "#2c7a30"}

PAGES = ["About this app (Home Page)", "Capacity by fuel", "Map of large plants", "How hard plants run"]


def fuel_group(fuel):
    """Return "Renewable" or "Not renewable" for one fuel name."""
    if fuel in FUELS and FUELS[fuel]["renewable"]:
        return "Renewable"
    return "Not renewable"


#[AI_REWRITE]
#
# def clean_name(text, missing="Not listed"):
#     """Tidy one plant or owner name for tables and the map tooltip."""
#     try:
#         text = text.strip()
#     except AttributeError:
#         # A blank cell is read as NaN, a number, which has no strip().
#         return missing
#     if text == "":
#         return missing
#     # Names typed in all capitals, such as "GRAVELINES", become
#     # "Gravelines". Mixed-case names such as "EDF Energy Renewables" are
#     # left alone so "EDF" stays in capitals.
#     if text.isupper():
#         text = text.title()
#     return text
#
# My version cleans a whole column at once with the pandas methods mentioned in class, so it needs no try/except trick for NaN
# and no .apply() call on every single value.

def clean_name(column, missing="Not listed"):
    """Tidy a column of plant or owner names for tables and the tooltip."""
    # Step 1: put "Not listed" in every blank (NaN) cell.
    column = column.fillna(missing)
    # Step 2: remove spaces from both ends of every name.
    column = column.str.strip()
    # Step 3: a name that was only spaces is now "", so mark it missing.
    column = column.replace("", missing)
    # Step 4: mark the names typed in all capitals, like "GRAVELINES".
    all_caps = column.str.isupper()
    # Step 5: title-case only those, so "GRAVELINES" becomes "Gravelines"
    # but "EDF Energy Renewables" keeps "EDF" in capitals.
    column.loc[all_caps] = column[all_caps].str.title()
    return column

def load_plants(path=DATA_PATH):
    """Read the CSV and add the columns the app needs.

    Returns None if the file is missing or lacks a needed column.
    """
    #[INPUT_CHECK] IDENTIFY & EXPLAIN
        # try/except handles a file problem without crashing the app. If the
        # data folder is missing, read_csv raises FileNotFoundError; if the CSV
        # lacks one of the COLUMNS, picking them raises KeyError. Either way
        # load_plants returns None, and main() shows a red st.error message
        # instead of a Python traceback.
        # Example: load_plants("missing.csv") returns None.
    try:
        plants = pd.read_csv(path)
        plants = plants[COLUMNS]
    except FileNotFoundError:
        return None
    except KeyError:
        return None
    plants["group"] = plants["primary_fuel"].apply(fuel_group)
    plants["name"] = clean_name(plants["name"])
    plants["owner"] = clean_name(plants["owner"])
    # Capacity factor: the share of the year's maximum possible output
    # that the plant actually produced, as a percent. The generation
    # figure is a WRI model estimate for 2017, not a reported number.
    most_possible = plants["capacity_mw"] * GWH_PER_MW_YEAR
    plants["capacity_factor"] = (plants["estimated_generation_gwh_2017"] / most_possible * 100).round(1)
    return plants

#[REUSE_FUNC] IDENTIFY & EXPLAIN
# The AI wrote one filter that all three question pages share. It keeps
# the rows whose country is in countries, whose fuel is in fuels, and
# whose capacity is at least min_mw. The default min_mw=0 means "no size
# limit", so Questions 1 and 3 call it without a size and only Question 2
# passes the slider's value.
# Example: filter_plants(plants, ["France"], ["Nuclear"]) keeps 19 plants
# (63,130 MW). Adding min_mw=4000 keeps 3: Cattenom, Gravelines and
# Paluel (15,980 MW).
def filter_plants(plants, countries, fuels, min_mw=0):
    """Keep the plants in any of the countries that use any of the fuels and have at least min_mw of capacity."""
    keep = (plants["country_long"].isin(countries) & plants["primary_fuel"].isin(fuels) & (plants["capacity_mw"] >= min_mw))
    return plants[keep]


def capacity_totals(plants):
    """Return the total MW and the renewable MW of a table of plants."""
    total = plants["capacity_mw"].sum()
    renewable_rows = plants[plants["group"] == "Renewable"]
    renewable = renewable_rows["capacity_mw"].sum()
    return total, renewable


def pick_zoom(shown):
    """Choose a map zoom level that fits every plant on the screen."""
    lat_spread = shown["latitude"].max() - shown["latitude"].min()
    lon_spread = shown["longitude"].max() - shown["longitude"].min()
    spread = max(lat_spread, lon_spread)
    if spread > 100:
        return 1
    elif spread > 40:
        return 2
    elif spread > 15:
        return 3
    return 4.5


def show_about(plants):
    """The landing page: who the app is for and how to read it."""
    st.header("About this app")
    st.write(
        "AI is pushing up the electricity demand of data centers. The "
        "International Energy Agency's report Energy and AI (2025) "
        "projects that data centers worldwide will use around 945 TWh "
        "of electricity in 2030, up from 415 TWh in 2024. A data center "
        "runs day and night, so its developer needs large-scale power "
        "that is available around the clock, and ideally low-carbon."
    )
    st.write(
        "This app is for a site-selection analyst comparing six "
        "countries. Use the menu on the left to move through three "
        "questions."
    )
    countries = sorted(plants["country_long"].value_counts().index)
    left, middle, right = st.columns(3)
    with left:
        st.metric("Power plants", f"{len(plants):,}")
    with middle:
        st.metric("Countries", len(countries))
    with right:
        st.metric("Listed capacity", f"{plants['capacity_mw'].sum():,.0f} MW")
    st.subheader("Read the results with care")
    st.write(
        "- The data comes from the Global Power Plant Database, version "
        "1.3.0, released in June 2021 and no longer updated. Plants built "
        "or closed since then are missing or still listed. For example, "
        "Germany shut its last three nuclear reactors in April 2023, but "
        "they still appear here.\n"
        "- The database covers grid-scale plants only, so totals are "
        "'listed capacity', not a country's full installed capacity.\n"
        "- Capacity factors use the database's estimated 2017 generation, "
        "a model estimate rather than a measured figure.\n"
        "- Nothing here shows whether a plant's power is still available "
        "to buy. Most of it already serves existing customers."
    )


def show_question_one(plants, countries):
    """Question 1: capacity by fuel type and the renewable share."""
    st.header("1. How is a country's capacity split across fuel types?")
    country = st.selectbox("Country", countries)
    country_plants = plants[plants["country_long"] == country]
    fuels_here = list(country_plants["primary_fuel"].value_counts().index)
    #[LIST_COMP] IDENTIFY & EXPLAIN
        # Builds the choices for the Fuel types box. It goes through the FUELS
        # keys in the dictionary's order and keeps a fuel only if this country
        # has at least one plant of it, so the box never offers an empty fuel.
        # Example: Brazil's plants use Hydro, Oil, Biomass, Wind, Gas, Solar,
        # Coal, Waste, Nuclear and Other, so fuel_options becomes ['Solar',
        # 'Wind', 'Hydro', 'Biomass', 'Nuclear', 'Gas', 'Coal', 'Oil', 'Waste',
        # 'Other'], with no Geothermal or Wave and Tidal.
    fuel_options = [fuel for fuel in FUELS if fuel in fuels_here]
    chosen = st.multiselect("Fuel types", fuel_options, default=fuel_options)

    total, renewable = capacity_totals(country_plants)
    left, right = st.columns(2)
    with left:
        st.metric("Listed capacity, all fuels", f"{total:,.0f} MW")
    with right:
        st.metric("Renewable share, all fuels", f"{renewable / total * 100:.1f}%")
    #[INPUT_CHECK] IDENTIFY & EXPLAIN
    # These if checks stop a page early with a yellow warning when the user
    # leaves nothing selected or the filters match no plants. The same kind
    # of check guards the map (no countries, or no plants above the slider)
    # and Question 3 (no countries, or no plants with an estimate).
    # Example: France with every fuel removed shows "Pick at least one
    # fuel type to see the chart." and draws no chart.
    if len(chosen) == 0:
        st.warning("Pick at least one fuel type to see the chart.")
        return

    shown = filter_plants(plants, [country], chosen)
    shown_total = shown["capacity_mw"].sum()
    st.write(f"The fuels you picked add up to {shown_total:,.0f} MW, " f"{shown_total / total * 100:.1f}% of {country}'s listed capacity.")

    table = shown.pivot_table(index="primary_fuel", columns="group", values="capacity_mw", aggfunc="sum", fill_value=0)
    # Put the biggest fuel first; pandas draws bars in the table's order.
    totals = shown.pivot_table(index="primary_fuel", values="capacity_mw", aggfunc="sum")
    totals = totals.sort_values("capacity_mw", ascending=False)
    table = table.reindex(totals.index)
    colors = [GROUP_COLORS[group] for group in table.columns]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    table.plot(kind="bar", stacked=True, color=colors, ax=ax, rot=45, title=f"Listed capacity by fuel type in {country}", xlabel="", ylabel="Listed capacity (MW)")
    ax.legend(list(table.columns))
    st.pyplot(fig)
    st.caption(
        "Renewable here means solar, wind, hydro, biomass, geothermal, "
        "and wave and tidal. Nuclear counts as not renewable even though "
        "it is low-carbon, so a country with a lot of nuclear, such as "
        "France, can have a low renewable share and still offer "
        "low-carbon power around the clock. Question 3 shows how much "
        "of the time each fuel actually runs."
    )

    if st.checkbox("Check the totals a second way (loop and dictionary)"):
        show_totals_check(shown)

#[LOOP_VS_PANDAS] IDENTIFY & EXPLAIN
# Question: How many MW of listed capacity does each fuel type have among
# the plants in the Question 1 chart?
def show_totals_check(shown):
    """Add up capacity by fuel with a loop, then with pandas, and compare.
    """
    # Loop and dictionary version: visit each plant row, read its fuel and
    # MW, and add the MW to that fuel's running total in loop_totals.
    loop_totals = {}
    for label in shown.index:
        fuel = shown.loc[label, "primary_fuel"]
        mw = shown.loc[label, "capacity_mw"]
        if fuel in loop_totals:
            loop_totals[fuel] += mw
        else:
            loop_totals[fuel] = mw

    # Pandas version: pivot_table groups the same rows by fuel and adds up
    # their MW in one step.
    pandas_totals = shown.pivot_table(index="primary_fuel", values="capacity_mw", aggfunc="sum")

    # Confirm both give the same result: compare each fuel's two totals.
    # Example: India's coal is 204,919.22 MW both ways. An exact == would
    # still flag 5 of India's 8 fuels, because adding decimals in a
    # different order changes the last digits, so a
    # gap under 0.01 MW counts as a match.
    fuels = []
    loop_column = []
    pandas_column = []
    all_match = True
    for fuel in loop_totals:
        loop_mw = loop_totals[fuel]
        pandas_mw = pandas_totals.loc[fuel, "capacity_mw"]
        fuels.append(fuel)
        loop_column.append(round(loop_mw, 2))
        pandas_column.append(round(pandas_mw, 2))
        # Adding decimals in a different order can change the last few
        # digits, so count totals within 0.01 MW as a match.
        if abs(loop_mw - pandas_mw) > 0.01:
            all_match = False

    check = pd.DataFrame({"Fuel": fuels, "Loop total (MW)": loop_column, "pandas total (MW)": pandas_column})
    st.dataframe(check, hide_index=True)
    if all_match:
        st.write("Both methods give the same total for every fuel.")
    else:
        st.warning("The two methods disagree for at least one fuel.")


def show_question_two(plants, countries):
    """Question 2: a map of one fuel's plants above a chosen size."""
    st.header("2. Where are the large plants of one fuel type?")
    map_countries = st.multiselect("Countries to map", countries, default=countries)
    fuel_options = list(FUELS)
    fuel = st.radio("Fuel type", fuel_options, index=fuel_options.index("Nuclear"), horizontal=True)
    min_mw = st.slider("Smallest plant to show (MW)", 0, 3000, 500, step=50)

    if len(map_countries) == 0:
        st.warning("Pick at least one country to map.")
        return
    shown = filter_plants(plants, map_countries, [fuel], min_mw)
    if len(shown) == 0:
        st.warning(f"No {fuel.lower()} plants of at least {min_mw:,} MW in the countries you picked. Try a lower minimum or another fuel.")
        return

    # Dot sizes are in screen pixels, so they differ at any zoom level.
    # The biggest plant shown gets MAX_DOT_PIXELS. The square root makes a
    # dot's area, not its width, grow in step with capacity: a plant with
    # 4 times the MW gets a dot 2 times as wide and 4 times the area.
    biggest_mw = shown["capacity_mw"].max()
    shown["radius"] = (shown["capacity_mw"] / biggest_mw) ** 0.5 \
        * MAX_DOT_PIXELS
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=shown,
        get_position=["longitude", "latitude"],
        get_radius="radius",
        # PyDeck reads a plain string as a column name or formula, so a
        # fixed word needs its own quotes inside: "'pixels'", not "pixels".
        radius_units="'pixels'",
        get_fill_color=FUELS[fuel]["color"],
        opacity=0.7,
        stroked=True,
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
        radius_min_pixels=2,
        pickable=True,
    )
    view = pdk.ViewState(latitude=shown["latitude"].mean(), longitude=shown["longitude"].mean(), zoom=pick_zoom(shown))
    tooltip = {"html": "<b>{name}</b><br/>{country_long}<br/>{primary_fuel}: {capacity_mw} MW<br/>Owner: {owner}"}
    st.subheader(f"{fuel} plants of at least {min_mw:,} MW")
    st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip, map_style="light"))
    st.caption(f"Each dot is one plant, and its area is proportional to "
               f"its capacity. The biggest dot is the largest plant shown "
               f"({biggest_mw:,.0f} MW), so sizes compare plants within "
               "this view only. Hover over a dot for its name, size and "
               "owner. Being near a large plant does not mean its power "
               "is free to buy.")

    st.write(f"{len(shown):,} plants, {shown['capacity_mw'].sum():,.0f} MW in total. The largest:")
    largest = shown.sort_values("capacity_mw", ascending=False).head(10)
    st.dataframe(pd.DataFrame({
        "Plant": list(largest["name"]),
        "Country": list(largest["country_long"]),
        "Capacity (MW)": list(largest["capacity_mw"]),
        "Owner": list(largest["owner"]),
    }), hide_index=True)


def show_question_three(plants, countries):
    """Question 3: median estimated capacity factor by country."""
    st.header("3. How hard do one fuel type's plants run?")
    # Comparing a number with NaN is always False, so this keeps only the
    # plants that have a capacity-factor estimate.
    estimated = plants[plants["capacity_factor"] >= 0]
    fuels_estimated = list(estimated["primary_fuel"].value_counts().index)
    fuel_options = [fuel for fuel in FUELS if fuel in fuels_estimated]
    fuel = st.radio("Fuel type", fuel_options, index=fuel_options.index("Nuclear"), horizontal=True)
    chosen = st.multiselect("Countries to compare", countries, default=countries)

    if len(chosen) == 0:
        st.warning("Pick at least one country to compare.")
        return
    shown = filter_plants(estimated, chosen, [fuel])
    if len(shown) == 0:
        st.warning(f"None of the countries you picked has a {fuel.lower()} plant with a capacity-factor estimate.")
        return

    table = shown.pivot_table(index="country_long", values="capacity_factor", aggfunc="median")
    table = table.sort_values("capacity_factor", ascending=False)
    # Matplotlib wants each color value from 0 to 1, not 0 to 255.
    rgb = tuple([value / 255 for value in FUELS[fuel]["color"]])
    fig, ax = plt.subplots(figsize=(8, 4))
    table.plot(kind="bar", color=rgb, ax=ax, rot=0, legend=False, xlabel="", ylabel="Median capacity factor (%)", title=f"Median estimated capacity factor of {fuel.lower()} plants")
    st.pyplot(fig)

    counts = shown["country_long"].value_counts()
    missing = [country for country in chosen if country not in counts]
    if len(missing) > 0:
        st.write(f"No {fuel.lower()} plants with an estimate in: " f"{', '.join(missing)}.")
    st.dataframe(pd.DataFrame({
        "Country": list(table.index),
        "Median capacity factor (%)": list(table["capacity_factor"]),
        "Plants counted": [counts[country] for country in table.index],
    }), hide_index=True)
    st.caption(
        "Capacity factor is a plant's 2017 estimated generation divided "
        "by what it would make running at full capacity all year. A "
        "median from only a few plants can swing a lot, so check the "
        "'Plants counted' column. The mix of plants matters too: "
        "Germany's 25 listed wind farms include many large offshore "
        "farms, which run more of the time than typical onshore "
        "turbines. These are model estimates from the database, not "
        "measured output."
    )


def main():
    st.title("Power for AI: A Six-Country Plant Explorer")
    plants = load_plants()
    if plants is None:
        st.error(f"Could not read the plant data at {DATA_PATH}. Check that the data folder sits next to app.py.")
        return
    countries = sorted(plants["country_long"].value_counts().index)

    with st.sidebar:
        page = st.radio("Go to", PAGES)

    if page == PAGES[0]:
        show_about(plants)
    elif page == PAGES[1]:
        show_question_one(plants, countries)
    elif page == PAGES[2]:
        show_question_two(plants, countries)
    else:
        show_question_three(plants, countries)


main()
