import os

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from helpers import *

st.set_page_config(layout = "wide")

# Load datasets and fill empty columns/cells

@st.cache_data
def load_datasets():
    current_dir = os.path.dirname(__file__)
    datasets_dir = os.path.join(current_dir, "datasets")

    # Dataset #1: Base food names, descriptions, and hrefs (links)
    # If there are duplicate food names and descriptions, we take the FIRST one
    foods_descs_hrefs = pd.read_csv(f"{datasets_dir}/foods_descs_hrefs.csv")
    foods_descs_hrefs = foods_descs_hrefs.fillna("")
    foods_descs_hrefs["food_description"] = foods_descs_hrefs[["food", "description"]].apply(combine_food_desc, axis = 1)
    foods_descs_hrefs = foods_descs_hrefs.drop_duplicates(subset = "food_description")
    food_desc_to_href_dict = dict(zip(foods_descs_hrefs["food_description"], foods_descs_hrefs["href"]))
    food_desc_to_food_dict = dict(zip(foods_descs_hrefs["food_description"], foods_descs_hrefs["food"]))

    # Dataset #2: Food items and their corresponding nutrients (rows = nutrients, columns = food)
    food_nutrients_all = []
    for i in range(6):
        food_nutrients = pd.read_csv(f"{datasets_dir}/food_nutrients_{i}.csv", header = [0, 1])
        food_nutrients = food_nutrients.iloc[3:].copy()
        food_nutrients.columns = pd.MultiIndex.from_tuples([
            (top, "" if "Unnamed" in str(bot) else bot) for top, bot in food_nutrients.columns
        ])
        food_nutrients = food_nutrients.fillna(0)

        # food_nutrients = food_nutrients.set_index(("Food", "Description")) # for some reason this line is very inconsistent
        food_nutrients.index = food_nutrients.iloc[:, 0]
        food_nutrients.index.name = ("Food", "Description")
        food_nutrients = food_nutrients.iloc[:, 1:]
        food_nutrients_all.append(food_nutrients)

    # Combine all, tranpose (so that rows = food), de-duplicate food (some food+description combinations are the same), and then transpose back
    food_nutrients_all = pd.concat(food_nutrients_all, axis = 1).T
    food_nutrients_all = food_nutrients_all[~food_nutrients_all.index.duplicated(keep = "first")].T

    # Dataset 3: Required nutrients for humans of different ages and genders
    required_nutrients = pd.read_csv(f"{datasets_dir}/required_nutrients.csv")
    required_nutrients = required_nutrients.set_index("Nutrient")
    demographics_dict = {
        "4_8": "4-8 years old",
        "9_13_M": "9-13 years old, male",
        "9_13_F": "9-13 years old, female",
        "14_18_M": "14-18 years old, male",
        "14_18_F": "14-18 years old, female",
        "19_50_M": "19-50 years old, male",
        "19_50_F": "19-50 years old, female",
        "51_70_M": "51-70 years old, male",
        "51_70_F": "51-70 years old, female",
        "71_M": "71 years old and above, male",
        "71_F": "71 years old and above, female",
        "Pregnant": "Pregnant",
        "Breastfeeding": "Breastfeeding"
    }

    # Dataset 4: Default food prices from the Department of Agriculture
    da_food_prices = pd.read_csv(f"{datasets_dir}/da_food_prices.csv")
    da_food_prices = da_food_prices.fillna("")
    da_food_prices = da_food_prices[da_food_prices["food"] != ""]
    da_food_prices["Food"] = da_food_prices.apply(combine_food_desc, axis = 1)
    agg_dict = {
        **{col: "first" for col in da_food_prices.columns}, "Price": "mean"
    }
    da_food_prices = da_food_prices.groupby("Food").agg(agg_dict).reset_index(drop = True)

    return foods_descs_hrefs, food_nutrients_all, food_desc_to_href_dict, food_desc_to_food_dict, required_nutrients, demographics_dict, da_food_prices

foods_descs_hrefs, food_nutrients_all, food_desc_to_href_dict, food_desc_to_food_dict, required_nutrients, demographics_dict, da_food_prices = load_datasets()

food_nutrients_all.columns = food_nutrients_all.columns.map(
    lambda x: tuple("" if pd.isna(level) else level for level in x)
)

def input_prices_max_qtys(food_descs_prices_max_qtys):
    rows = []
    create_price_headers()
    for i, (food_desc, price, max_qty) in enumerate(food_descs_prices_max_qtys):

        price_key = f"price_{food_desc}"
        if price_key not in st.session_state:
            st.session_state[price_key] = price
        max_qty_key = f"max_qty_{food_desc}"
        if max_qty_key not in st.session_state:
            st.session_state[max_qty_key] = max_qty
        
        col1, col2, col3, col4 = st.columns([0.1, 0.2, 0.35, 0.35])
        with col1:
            st.markdown(create_text_with_margin(f"{i+1}", 6, 0), unsafe_allow_html = True)
        with col2:
            href = food_desc_to_href_dict.get(food_desc, "")
            food = food_desc_to_food_dict.get(food_desc, "")
            st.link_button(food, f"https://www.eatthismuch.com{href}")
        with col3:
            price = st.number_input("Price", min_value = 0.0, step = 0.01, key = price_key, label_visibility = "collapsed", value = st.session_state[price_key])
        with col4: 
            max_qty = st.number_input("Maximum quantity", min_value = 0.0, step = 1.0, key = max_qty_key, label_visibility = "collapsed", value = st.session_state[max_qty_key])
           
        rows.append({
            "Food": food_desc, 
            "Price": st.session_state[price_key],
            "Maximum Quantity": st.session_state[max_qty_key]
        })

    food_descs_prices_max_qtys_df = pd.DataFrame(rows)
    valid_prices_max_qtys = (food_descs_prices_max_qtys_df["Price"] > 0).all() and (food_descs_prices_max_qtys_df["Maximum Quantity"] > 0).all()
    if not valid_prices_max_qtys:
        st.info("Please fill up all prices / maximum quantities: Some foods have a price / maximum quantity of 0.")
    else:
        csv = food_descs_prices_max_qtys_df.to_csv(index = False)
        st.download_button("Download price and maximum quantity data", csv, "food_prices_max_qtys.csv", "text/csv")

    return food_descs_prices_max_qtys_df, valid_prices_max_qtys

def input_demographics(demographic_counts):
    
    rows = []

    first_demographic, first_count = list(demographic_counts.items())[0]
    first_display = demographics_dict[first_demographic]
    key = f"demographic_{first_demographic}"
    if key not in st.session_state:
        st.session_state[key] = first_count
    first_count = st.number_input(first_display, min_value = 0, step = 1, key = key, value = st.session_state[key])
    rows.append({"Demographic": first_demographic, "Count": first_count})

    col1, col2 = st.columns([0.5, 0.5])

    for i, (demographic, count) in enumerate(list(demographic_counts.items())[1:], start = 1):
        demographic_display = demographics_dict[demographic]

        key = f"demographic_{demographic}"
        if key not in st.session_state:
            st.session_state[key] = count

        if i % 2 == 1: # male
            with col1:
                count = st.number_input(demographic_display, min_value = 0, step = 1, key = key, value = st.session_state[key])
        else: # female
            with col2:
                count = st.number_input(demographic_display, min_value = 0, step = 1, key = key, value = st.session_state[key])
        rows.append({"Demographic": demographic, "Count": count})
    
    demographic_df = pd.DataFrame(rows)
    valid_demographics = demographic_df["Count"].sum() > 0
    if not valid_demographics:
        st.info("Please make sure to have at least one person.")
    else:
        csv = demographic_df.to_csv(index = False)
        st.download_button("Download demographic data", csv, "demographics.csv", "text/csv")

    return demographic_df, valid_demographics

st.title("Affordable Nutrition")
st.markdown("<i>Using operations research to minimize cost while achieving nutritional requirements</i>", unsafe_allow_html = True)

with st.sidebar:
    user_type = st.radio("Input", ["New User", "Returning User"])

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["Welcome", "Demographics", "Prices", "Input", "Result", "Math"])

with tab1:
    st.header("What is This?")
    st.write("""
<b>Affordable Nutrition</b> is a web application that allows you to find a combination of food with the lowest cost,
based on your personal food preferences and the food prices in your local supermarket or wet market. 
Nutrition data of more than 6000 food items were retrieved from [EatThisMuch](https://www.eatthismuch.com/food/browse?type=food),
and nutrition requirements were collected from the [Office of Dietary Supplements](https://ods.od.nih.gov/) of the National Institutes of Health.
\n\nTo find the lowest cost, it uses a mathematical technique from the field of <i>operations research</i> called <b>linear programming</b>. 
This method is able to minimize or maximize a variable, given conditions that should be satisfied. 
In our case, we want to minimize cost, while having enough nutrition and not eating too much of particular food. 
(If you are interested in the mathematical details, check out the "Math" tab.)
""", unsafe_allow_html = True)
    st.header("Instructions for Use")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("New User")
        st.markdown("""
1. Select "New User" at the sidebar. 
2. In the "Demographics" tab, input how many people of each age and gender are eating.
3. In the "Prices" tab, you can check the box to use sample price data from the Department of Agriculture. If you want to use prices from your supermarket or wet market:
    \n\ta. Select the food items from the dropdown menu.
    \n\tb. Click the food item to be redirected to the [website](https://www.eatthismuch.com/food/browse?type=food) from which nutrition facts were collected.
    \n\tc. Input the prices of the food based on your supermarket or wet market. 
    \n\td. Input the maximum quantity based on your willingness (or the feasibility/practicality) of eating a certain food. (e.g. Eating too much garlic would make you smell bad.)
4. For both "Demographics" and "Price", click the "Download Data" button to download a CSV (table) of your selected food and prices. The next time you come, you can input a file instead of manually typing all the prices again.
5. In the "Input" tab, check that your inputs in the previous two tabs make sense.
6. Click the "Result" tab and find out what is the best food combination for you.
""")
    with col2:
        st.subheader("Returning User")
        st.markdown("""
1. Select "Returning User" at the sidebar. 
2. Upload the demographics and prices CSV files in the correct locations.
3. Go to Step 5 of New User.
""")

    st.header("Warning")
    st.markdown("""
1. This is <b>NOT</b> a substitute for advice from a nutritionist. 
2. Nutritional data may not be accurate, as the food you buy may have different nutritional qualities from the food listed here.
""", unsafe_allow_html = True) 
    
with tab2:

    st.write("The right amount of nutrition depends on a person's age, gender, and whether they are pregnant or breastfeeding.")

    if user_type == "New User": 
        demographic_counts = {demographic: 0 for demographic in demographics_dict.keys()}
        demographic_df, valid_demographics = input_demographics(demographic_counts)
    else:
        with st.sidebar:
            demographics_csv = st.file_uploader("Upload the demographics CSV file", type = "csv")
        if demographics_csv is not None:
            demographics = pd.read_csv(demographics_csv)
            if "Demographic" in demographics.columns and "Count" in demographics.columns:
                demographic_counts = dict(zip(demographics["Demographic"], demographics["Count"]))
                demographic_df, valid_demographics = input_demographics(demographic_counts)
            else:
                demographic_df = pd.DataFrame()
                valid_demographics = False
                st.warning("Please check the content of your demographics CSV file.")
        else:
            demographic_df = pd.DataFrame()
            valid_demographics = False
            st.warning("Please upload the demographics CSV file, or click 'New User' to input demographics.")

with tab3:
    available_foods_descs = foods_descs_hrefs["food_description"].loc[:6000].tolist()
    da_food_prices_link = "https://www.da.gov.ph/wp-content/uploads/2026/08/Weekly-Average-Prices-August-17-23-2026.pdf"
    use_da_data = st.checkbox(
        "Do you want to use data from the Department of Agriculture?", 
        help = f"Food names and prices retrieved from the [Department of Agriculture (DA)]({da_food_prices_link})'s Weekly Average Prices; relationship between DA food names to EatThisMuch.com food names manually mapped, and maximum food amounts were also done manually."
    )
    if user_type == "New User" and not use_da_data:
        selected_food_descs = st.multiselect(
            "Select Food Here:", available_foods_descs, 
            help = "Food names and nutrients retrieved from [EatThisMuch.com](https://www.eatthismuch.com/food/browse?type=food).")
        selected_food_descs_prices_max_qtys = [(food_desc, 0.0, 0.0) for food_desc in selected_food_descs]
        if len(selected_food_descs) > 0:
            food_descs_prices_max_qtys_df, valid_prices_max_qtys = input_prices_max_qtys(selected_food_descs_prices_max_qtys)
            food_descs_prices_max_qtys_is_valid = True
        else:
            food_descs_prices_max_qtys_df = pd.DataFrame()
            valid_prices_max_qtys = False
            st.info("Please input the foods you want to consume using the dropdown above.")

    else:
        if use_da_data:
            food_descs_prices_max_qtys_df = da_food_prices
            food_descs_prices_max_qtys_exists = True
            food_descs_prices_max_qtys_is_valid = True
        else:
            with st.sidebar:
                food_descs_prices_max_qtys_csv = st.file_uploader("Upload the prices/maximum quantities CSV file", type = "csv")
            if food_descs_prices_max_qtys_csv is not None:
                food_descs_prices_max_qtys_df = pd.read_csv(food_descs_prices_max_qtys_csv)
                food_descs_prices_max_qtys_exists = True
                if "Food" in food_descs_prices_max_qtys_df.columns and "Price" in food_descs_prices_max_qtys_df.columns and "Maximum Quantity" in food_descs_prices_max_qtys_df.columns:
                    food_descs_prices_max_qtys_is_valid = True
                else:
                    food_descs_prices_max_qtys_is_valid = False
            else:
                food_descs_prices_max_qtys_df = pd.DataFrame()
                food_descs_prices_max_qtys_exists = False
                food_descs_prices_max_qtys_is_valid = False
                
        if food_descs_prices_max_qtys_is_valid:

            valid_food_descs = []
            invalid_food_descs = []
            for food_desc in food_descs_prices_max_qtys_df["Food"]:
                if food_desc in available_foods_descs:
                    valid_food_descs.append(food_desc)
                else:
                    food_desc_valid, score = find_best_match(food_desc, available_foods_descs)
                    invalid_food_descs.append((food_desc, food_desc_valid, score))
            
            if len(invalid_food_descs) > 0:
                plural = " was" if len(invalid_food_descs) == 1 else "es were"
                warning = f"No exact match{plural} found for the following food:"
                for invalid_food_desc in invalid_food_descs:
                    food_desc, food_desc_valid, score = invalid_food_desc
                    warning += f"\n- '{food_desc}' (closest match '{food_desc_valid}' with score {score})"
                st.warning(warning)

            selected_food_descs = st.multiselect("Select Food Here:", available_foods_descs, default = valid_food_descs)
            food_descs_price_dict = dict(zip(food_descs_prices_max_qtys_df["Food"], food_descs_prices_max_qtys_df["Price"]))
            food_descs_max_qty_dict = dict(zip(food_descs_prices_max_qtys_df["Food"], food_descs_prices_max_qtys_df["Maximum Quantity"]))
            selected_food_descs_prices_max_qtys = [
                (food_desc, float(food_descs_price_dict.get(food_desc, 0)), float(food_descs_max_qty_dict.get(food_desc, 0)))
                for food_desc in selected_food_descs
            ]
            if len(selected_food_descs) > 0:
                food_descs_prices_max_qtys_df, valid_prices_max_qtys = input_prices_max_qtys(selected_food_descs_prices_max_qtys)
            else:
                st.info("Please input the foods you want to consume using the dropdown above.")
        elif food_descs_prices_max_qtys_exists:
            st.warning("Please check the content of your prices and maximum quantities CSV file.")
        else:
            st.warning("Please upload the prices CSV file, or click 'New User' to input prices.")

with tab4:

    all_inputs_complete = (
        (user_type == "Returning User" and demographic_df is not None and food_descs_prices_max_qtys_df is not None)
        or
        (user_type == "New User" and len(selected_food_descs) > 0)
    )

    # Show user all inputs to confirm
    if all_inputs_complete:
        
        if valid_demographics and valid_prices_max_qtys:

            st.write("Here, you can check if the food items you selected are displaying the correct nutrients, and confirm your input for prices and maximum quantities. If there are any unexpected numbers, please take a screenshot and inform me.")
        
            # Split "food [desc]" into (food, desc) for matching
            selected_food_descs_split = []
            for selected_food_desc in selected_food_descs:
                food, desc = split_food_desc(selected_food_desc)
                selected_food_descs_split.append((food, desc))

            # Select columns (food+descriptions) and rename indices (nutrients)
            selected_food_nutrients = food_nutrients_all[selected_food_descs_split].copy()
            selected_food_nutrients.index = selected_food_nutrients.index.map(map_nutrients)

            # Filter indices for common nutrients
            nutrients_to_include = [nutrient for nutrient in required_nutrients.index if nutrient in selected_food_nutrients.index]
            selected_food_nutrients = selected_food_nutrients.loc[nutrients_to_include]
            required_nutrients = required_nutrients.loc[nutrients_to_include]

            # Format selected food and their nutrients for display (note the replacement of the double quote with \u2033)
            selected_food_nutrients_display = selected_food_nutrients.copy()
            selected_food_nutrients_display.columns = pd.MultiIndex.from_tuples([
                tuple(
                    value.replace('"', '\u2033') if isinstance(value, str) else value
                    for value in col
                ) for col in selected_food_nutrients_display.columns
            ])

            # Format total required nutrients for display
            total_required_nutrients = pd.DataFrame({
                "Nutrient": nutrients_to_include,
                "Amount": required_nutrients.values @ demographic_df["Count"].values
            })

            st.subheader("Nutrients in Food (mg/kg)")
            st.dataframe(selected_food_nutrients_display)
            col1, col2 = st.columns([0.5, 0.5])
            with col1:
                st.subheader("Required Nutrients (mg)")
                st.dataframe(total_required_nutrients, hide_index = True)
            with col2:
                st.subheader("Food Prices (₱) + Maximum Quantities (g)")
                st.dataframe(food_descs_prices_max_qtys_df, hide_index = True)
            
            # Implement linear programming
            A = np.vstack([
                -selected_food_nutrients.values, 
                np.identity(selected_food_nutrients.shape[1])
            ])
            b = np.concatenate([
                -total_required_nutrients["Amount"].values,
                food_descs_prices_max_qtys_df["Maximum Quantity"].values / 1000 # input is in grams, convert to kg
            ])
            c = food_descs_prices_max_qtys_df["Price"].values

        else:
            st.info("Please check demographic and price inputs first.")
            
    else:
        st.info("Please upload/input demographics and prices first.")

with tab5:
    if all_inputs_complete:
        
        if valid_demographics and valid_prices_max_qtys:  

            result = implement_lp(A, b, c)

            if result.success == False:
                complete_nutrients = False
                # Warn the user about the unattainable nutrients
                st.warning("The nutrients in the following table cannot be attained. The results below only consider the remaining nutrients. Try to add more food, or decrease the maximum quantities.")
                max_possible_vs_required = pd.DataFrame({
                    "Maximum Possible": selected_food_nutrients.values @ food_descs_prices_max_qtys_df["Maximum Quantity"].values / 1000,
                    "Required": total_required_nutrients["Amount"].values
                }, index = nutrients_to_include)
                unattainable_nutrients_df = max_possible_vs_required[max_possible_vs_required["Maximum Possible"] < max_possible_vs_required["Required"]]
                st.dataframe(unattainable_nutrients_df)

                # Revise A and b in the linear programming without the unattainable nutrients
                unattainable_nutrients = unattainable_nutrients_df.index
                selected_food_nutrients = selected_food_nutrients[
                    ~selected_food_nutrients.index.isin(unattainable_nutrients)
                ]
                total_required_nutrients = total_required_nutrients[
                    ~total_required_nutrients["Nutrient"].isin(unattainable_nutrients)
                ]

                # Implement linear programming a second time
                A = np.vstack([
                    -selected_food_nutrients.values, 
                    np.identity(selected_food_nutrients.shape[1])
                ])
                b = np.concatenate([
                    -total_required_nutrients["Amount"].values,
                    food_descs_prices_max_qtys_df["Maximum Quantity"].values / 1000 # input is in grams, convert to kg
                ])
                result = implement_lp(A, b, c)
            else:
                st.success("A food combination that satisfies your requirements is found!")
                complete_nutrients = True
        
            # Costs
            st.metric("Minimum Cost", f"₱{result.fun:.2f}")
            st.header("Best Food Combination")
            if result.fun > 0.01:
                if complete_nutrients:
                    st.caption("What amount of food should be consumed to attain complete nutrition, and how much does each cost?")
                else:
                    st.caption("What amount of food should be consumed to attain complete nutrients (except for the nutrients mentioned above), and how much does each cost?")
                result_food_df = pd.DataFrame({
                    "Food": simplify_food_desc(selected_food_nutrients.columns),
                    "Amount (kg)": result.x,
                    "Price (per kg)": food_descs_prices_max_qtys_df["Price"],
                    "Price": result.x * food_descs_prices_max_qtys_df["Price"]
                })
                for i in range(result_food_df.shape[0]):
                    if result_food_df["Amount (kg)"].iloc[i] > 1e-6:
                        st.metric(
                            result_food_df["Food"].iloc[i], 
                            f"{result_food_df["Amount (kg)"].iloc[i] * 1000 :.2f} g (₱{result_food_df["Price"].iloc[i]:.2f})"
                        )
            else:
                st.error("Food combination cannot be generated.")

            # Table
            st.header("Nutrient Distribution (mg)")
            st.caption("How much nutrient is contributed by each food, and how does it compare to the requirement?")
            filtered_nutrients_to_include = total_required_nutrients["Nutrient"].tolist()
            num_filtered_nutrients = len(filtered_nutrients_to_include)
            if num_filtered_nutrients > 0:
                result_nutrient_df = pd.DataFrame({
                    "Nutrient": filtered_nutrients_to_include,
                    "Required": -b[:num_filtered_nutrients],
                    "Actual": (-A @ result.x)[:num_filtered_nutrients],
                    **{
                        food_descs_prices_max_qtys_df["Food"].iloc[j]: -A[:num_filtered_nutrients, j] * result.x[j] 
                        for j in range(food_descs_prices_max_qtys_df.shape[0])
                        if result.x[j] != 0
                    }
                })
                st.dataframe(result_nutrient_df, hide_index = True)
            else:
                result_nutrient_df = pd.DataFrame()
                st.error("Table cannot be generated.")

            # Bar chart
            st.header("Actual Consumption as a Percentage of Required Consumption")
            st.caption("If you follow this diet, what percentage of the required consumption are you actually consuming? (The black line represents 100%.)")
            if len(result_nutrient_df) > 0:
                fig = px.bar(
                    x = result_nutrient_df["Actual"] / result_nutrient_df["Required"] * 100,
                    y = filtered_nutrients_to_include,
                    labels = {"x": "Percentage", "y": "Nutrient"},
                )
                fig.add_vline(x = 100, line_dash = "dash", line_color = "black")
                fig.update_yaxes(autorange = "reversed")
                fig.update_layout(width = 800, height = 500)
                st.plotly_chart(fig, width = "content")
            else:
                st.error("Chart cannot be generated.")

            # Pie charts
            st.header("Nutrient Breakdown")
            st.caption("How much does each food contribute to your actual consumption of each nutrient?")

            if len(result_nutrient_df) > 0:
                result_nutrient_df_breakdown = result_nutrient_df.drop(columns = ["Required", "Actual"]).set_index("Nutrient")
                result_nutrient_df_breakdown.columns = simplify_food_desc([
                    split_food_desc(food_desc) for food_desc in result_nutrient_df_breakdown.columns
                ])
    
                # Prepare the mapping from food (with nonzero contribution) to colors
                plotly_colors = px.colors.qualitative.Plotly
                nonzero_food = result_nutrient_df_breakdown.columns
                color_dict = {nonzero_food[i] : plotly_colors[i % len(plotly_colors)] for i in range(len(nonzero_food))}
                color_dict["Other"] = "#63666A"

                # Input for pie chart
                combine_small_contribution = st.checkbox("Combine foods with small contribution", value = True, help = "Combine foods with less than 5% contribution to each nutrient")
                nutrients_for_pie_chart = st.multiselect("Nutrients to show", filtered_nutrients_to_include, default = filtered_nutrients_to_include)

                for nutrient in nutrients_for_pie_chart:
                    # Extract the contribution for one nutrient
                    single_nutrient_breakdown = pd.DataFrame(result_nutrient_df_breakdown.loc[nutrient]).reset_index()
                    single_nutrient_breakdown.columns = ["Food", "Amount (mg)"]

                    # Combine small contributions to "Other" if toggled
                    if combine_small_contribution:
                        single_nutrient_breakdown["Proportion"] = single_nutrient_breakdown["Amount (mg)"] / single_nutrient_breakdown["Amount (mg)"].sum()
                        single_nutrient_breakdown["Food"] = np.where(
                            single_nutrient_breakdown["Proportion"] > 0.05, single_nutrient_breakdown["Food"], "Other"
                        )
                        single_nutrient_breakdown = single_nutrient_breakdown[["Amount (mg)", "Food"]].groupby("Food").sum().reset_index()
                        single_nutrient_breakdown = single_nutrient_breakdown[single_nutrient_breakdown["Amount (mg)"] > 0] # If there is only one food contributing to that nutrient

                    single_nutrient_breakdown["Annotation"] = single_nutrient_breakdown["Amount (mg)"].apply(convert_amount_readable)
                    single_nutrient_total = convert_amount_readable(single_nutrient_breakdown["Amount (mg)"].sum())

                    fig = px.pie(
                        single_nutrient_breakdown,
                        names = "Food", values = "Amount (mg)",
                        title = f"{nutrient} ({single_nutrient_total})",
                        color = "Food",
                        color_discrete_map = color_dict
                    )
                    fig.update_traces(
                        hovertemplate="%{customdata}",
                        customdata = single_nutrient_breakdown["Annotation"],
                        hoverinfo = "label+percent+text", 
                        textinfo = "label+percent"
                    )
                    st.plotly_chart(fig, width = "content")

            else:
                st.error("Chart cannot be generated.")
                        
        else:
            st.info("Please check demographic and price inputs first.")
        
    else:
        st.info("Please upload/input demographics and prices first.")

with tab6:

    st.write("Define the following variables:")
    st.latex(r"""\begin{aligned}
        x_{j}  &= \text{Number of kg of food item }j\text{ associated with the lowest cost} \\
        N      &= \text{Number of nutrients} \\
        F      &= \text{Number of food items} \\
        a_{ij} &= \text{Amount (mg) of nutrient }i\text{ in one kg of food item }j \\
        r_{i}  &= \text{Required amount (mg) of nutrient }i \\
        c_{j}  &= \text{Cost per kg of food item }j \\
        m_{j}  &= \text{Maximum amount (kg) of food item }j \\
    \end{aligned}""")

    st.write("Then the problem is formulated as")
    st.latex(r"""\begin{aligned}
        &\text{Minimize} &&\sum_{j=1}^{F} c_{j} x_{j} \\
        &\text{Subject to} \\
        & &&\sum_{j=1}^{F} a_{ij} x_{j} \geq r_{i} &&\text{ for each nutrient $i=1,2,\ldots,N$} \\
        & &&0 \leq x_{j} \leq m_{j}                &&\text{ for each food item $j=1,2,\ldots,F$}
    \end{aligned}""")

    st.write("In other words, minimize total cost, such that the consumption of each nutrient is above the requirement and each food item is below the maximum (and non-negative). Note that this model does not take into account nutrient limits.")

            #     A = np.vstack([
            #     -selected_food_nutrients.values, 
            #     np.identity(selected_food_nutrients.shape[1])
            # ])
            # b = np.concatenate([
            #     -total_required_nutrients["Amount"].values,
            #     food_descs_prices_max_qtys_df["Maximum Quantity"].values / 1000 # input is in grams, convert to kg
            # ])
            # c = food_descs_prices_max_qtys_df["Price"].values