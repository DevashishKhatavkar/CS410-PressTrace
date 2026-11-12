import streamlit as st


st.set_page_config(page_title="PressTrace", layout="wide")
st.title("PressTrace")
st.write("PressTrace measures how much news articles depend on the press releases they are based on.")
st.markdown("""
**How to use**
- **Compare**: pick an event type, release and article to see them side by side with copied/paraphrased/original highlighting.
- **Outlets**: compare dependency patterns across all outlets and event types.
""")