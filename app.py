"""Web interface entry point.

Run with:  python -m streamlit run app.py
"""

from resume_analyzer.web.page import WebApp

if __name__ == "__main__":
    WebApp().run()
