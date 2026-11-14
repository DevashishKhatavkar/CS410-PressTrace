import streamlit as st


st.set_page_config(page_title="PressTrace", layout="wide")


def show_home():
    st.title("PressTrace")
    st.write("PressTrace measures how much news articles depend on the press releases they are based on.")
    st.markdown("""
**How to use**
- **Compare**: pick an event type, release and article to see them side by side with copied/paraphrased/original highlighting.
- **Outlets**: compare dependency patterns across all outlets and event types.
""")


# Sidebar menu: names each page (otherwise Streamlit uses file names, e.g. "app").
# New pages must be added to this list.
pages = [
    st.Page(show_home, title="Home", default=True),
    st.Page("pages/1_Compare.py", title="Compare"),
    st.Page("pages/2_Outlets.py", title="Outlets"),
]
st.navigation(pages).run()
