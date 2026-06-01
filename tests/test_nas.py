from tiger_local.nas import INVESTMENT_SUBDIRS, create_investment_tree


def test_create_investment_tree(tmp_path):
    result = create_investment_tree(tmp_path / "investment")
    assert {item["name"] for item in result["directories"]} == set(INVESTMENT_SUBDIRS)
    for name in INVESTMENT_SUBDIRS:
        assert (tmp_path / "investment" / name).is_dir()

