import json

import pytest

from monitor.story import embed

BLOCK = '<p>a</p><script type="application/json" id="figures">{}</script><p>b</p>'


def test_embed_replaces_only_the_figures_block():
    page = embed(BLOCK, {"name": "SECURITIZAÇÃO"})
    assert page.startswith("<p>a</p>") and page.endswith("<p>b</p>")
    assert json.loads(page.split('id="figures">')[1].split("</script>")[0]) == {
        "name": "SECURITIZAÇÃO"
    }


def test_embed_cannot_close_the_script_early():
    page = embed(BLOCK, {"name": "</script><b>x</b>"})
    assert page.count("</script>") == 1


def test_embed_refuses_a_page_without_the_block():
    with pytest.raises(ValueError, match="found 0"):
        embed("<p>a</p>", {})
