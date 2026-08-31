import streamlit as st
from thefuzz import fuzz
from scipy.optimize import linprog

##### FOOD-DESCRIPTION RELATED FORMATTING FUNCTIONS

def split_food_desc(food_desc):
    if "[" in food_desc:
        food_desc_split = food_desc.split("[")
        food = food_desc_split[0][:-1]
        desc = food_desc_split[1][:-1]
    else:
        food = food_desc
        desc = ""
    return food, desc

def combine_food_desc(row):
    food = row["food"]
    desc = row["description"]
    if desc == "":
        return food
    else:
        return f"{food} [{desc}]"

def simplify_food_desc(food_desc_tuple_list):
    food_list = [food_desc_tuple[0] for food_desc_tuple in food_desc_tuple_list]
    food_counts = {}
    
    for food in food_list:
        if food not in food_counts: food_counts[food] = 1
        else: food_counts[food] += 1
    
    simple_display = []
    for i, food in enumerate(food_list):
        if food_counts[food] > 1:
            desc = food_desc_tuple_list[i][1]
            simple_display.append(combine_food_desc(food, desc))
        else:
            simple_display.append(food)
    return simple_display

def find_best_match(food_input, food_description):
    scores = {food: fuzz.partial_ratio(food, food_input) for food in food_description}
    sorted_scores = dict(sorted(scores.items(), key = lambda kv: kv[1], reverse = True)) # sort by value (score), descending
    return list(sorted_scores.items())[0]

# HTML Formatting 

def create_text_with_margin(text, top_margin, bottom_margin):
    return f"""<p style='margin-top:{top_margin}px; margin-bottom:{bottom_margin}px'>{text}</p>"""

def create_price_headers():
    col1, col2, col3, col4 = st.columns([0.1, 0.2, 0.35, 0.35])
    with col1:
        st.markdown(create_text_with_margin("#", 0, 10), unsafe_allow_html = True)
    with col2:
        st.markdown(create_text_with_margin("Food", 0, 10), unsafe_allow_html = True, help = "Click the link for more details about the nutrition facts.")
    with col3:
        st.markdown(create_text_with_margin("Price", 0, 10), unsafe_allow_html = True)
    with col4:
        st.markdown(create_text_with_margin("Maximum Quantity (g)", 0, 10), unsafe_allow_html = True, help = "Maximum quantity of a certain food that you are willing to consume.")

# Website: Required nutrients (display)
# The ones not here stay the same
nutrients_dict = {
    "Thiamine": "Vitamin B1 (Thiamin)",
    "Riboflavin (B2)": "Vitamin B2 (Riboflavin)",
    "Niacin": "Vitamin B3 (Niacin)",
    "Folate (B9)": "Vitamin B9 (Folate)",
    "Carbs": "Carbohydrates"
}
def map_nutrients(x):
    return nutrients_dict.get(x, x)

def convert_amount_readable(amount):
    if amount > 1000:
        return str(round(amount / 1000, 2)) + " g"
    elif amount > 1:
        return str(round(amount, 2)) + " mg"
    elif amount > 0.001:
        return str(round(amount * 1000, 2)) + " mcg"
    else:
        return str(round(amount * 1000000)) + " ng"

def implement_lp(A, b, c):
    if A.shape[0] != b.shape[0]:
        error_message = f"Unequal number: coefficient matrix has {A.shape[0]} rows and right-hand side vector has {b.shape[0]} entries"
        st.error(error_message)
        raise ValueError(error_message)
    if A.shape[1] != c.shape[0]:
        error_message = f"Unequal number: coefficient matrix has {A.shape[1]} columns and objective coefficient vector has {c.shape[0]} entries"
        st.error(error_message)
        raise ValueError(error_message)
    
    result = linprog(c = c, A_ub = A, b_ub = b)
    return result