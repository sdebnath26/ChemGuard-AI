from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_demo():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    assert app.success[0].value == "PASS"
