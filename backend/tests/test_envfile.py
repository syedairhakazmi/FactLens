import os

import app.envfile as envfile

def test_parse_reads_names_and_values ():
    text = "A=1\nB = two words\n\n# comment\nexport C=3\nNOEQUALS\n1BAD=x\nD=a=b\n"
    assert envfile.parse (text) == {"A": "1", "B": "two words", "C": "3", "D": "a=b"}

def test_quotes_and_inline_comments ():
    text = 'A="quoted value"\nB=\'single\'\nC=plain # trailing comment\nD="has # inside"\n'
    assert envfile.parse (text) == {"A": "quoted value", "B": "single", "C": "plain", "D": "has # inside"}

def test_empty_values_are_skipped ():
    assert envfile.parse ("GROQ_API_KEY=\nOTHER=\"\"\nKEPT=yes\n") == {"KEPT": "yes"}

def test_load_replaces_existing_values_by_default (tmp_path, monkeypatch):
    monkeypatch.setenv ("FACTLENS_TEST_SETTING", "old")
    monkeypatch.delenv ("FACTLENS_TEST_NEW", raising = False)
    path = tmp_path / ".env"
    path.write_text ("FACTLENS_TEST_SETTING=new\nFACTLENS_TEST_NEW=added\n", encoding = "utf-8")
    names = envfile.load_env_file (str (path))
    assert sorted (names) == ["FACTLENS_TEST_NEW", "FACTLENS_TEST_SETTING"]
    assert os.environ ["FACTLENS_TEST_SETTING"] == "new" and os.environ ["FACTLENS_TEST_NEW"] == "added"
    monkeypatch.delenv ("FACTLENS_TEST_NEW")

def test_load_can_keep_existing_values (tmp_path, monkeypatch):
    monkeypatch.setenv ("FACTLENS_TEST_SETTING", "old")
    path = tmp_path / ".env"
    path.write_text ("FACTLENS_TEST_SETTING=new\n", encoding = "utf-8")
    assert envfile.load_env_file (str (path), override = False) == []
    assert os.environ ["FACTLENS_TEST_SETTING"] == "old"

def test_missing_file_sets_nothing (tmp_path):
    assert envfile.load_env_file (str (tmp_path / "nope.env")) == []

def test_a_byte_order_mark_is_ignored (tmp_path, monkeypatch):
    monkeypatch.delenv ("FACTLENS_TEST_BOM", raising = False)
    path = tmp_path / ".env"
    path.write_bytes (b"\xef\xbb\xbfFACTLENS_TEST_BOM=ok\n")      # what some Windows editors save
    assert envfile.load_env_file (str (path)) == ["FACTLENS_TEST_BOM"]
    assert os.environ ["FACTLENS_TEST_BOM"] == "ok"
    monkeypatch.delenv ("FACTLENS_TEST_BOM")

def test_load_returns_names_never_values (tmp_path, monkeypatch):
    monkeypatch.delenv ("FACTLENS_TEST_SECRET", raising = False)
    path = tmp_path / ".env"
    path.write_text ("FACTLENS_TEST_SECRET=super-secret-value\n", encoding = "utf-8")
    names = envfile.load_env_file (str (path))
    assert names == ["FACTLENS_TEST_SECRET"] and "super-secret-value" not in repr (names)
    monkeypatch.delenv ("FACTLENS_TEST_SECRET")

def test_default_loading_can_be_switched_off (monkeypatch):
    monkeypatch.setenv ("FACTLENS_NO_DOTENV", "1")
    assert envfile.load_default () == []

def test_the_template_is_valid_and_holds_no_secret ():
    template = os.path.join (os.path.dirname (envfile.__file__), "..", ".env.example")
    with open (template, encoding = "utf-8") as file:
        text = file.read ()
    assert "gsk_" not in text and envfile.parse (text) == {}      # every value in the template is empty or commented out
