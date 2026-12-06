from us_desk.data.loader import load_universe_config


def test_data_v0_defaults_match_desk_decision() -> None:
    cfg = load_universe_config()
    assert cfg["bar_source_primary"] == "yfinance"
    assert cfg["universe_primary"] == "sp500"