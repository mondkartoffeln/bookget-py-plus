import pytest

from bookget.adapters.other.kariya import KariyaAdapter
from bookget.adapters.registry import AdapterRegistry
from bookget.exceptions import MetadataExtractionError


DETAIL_URL = "https://kotenseki.city.kariya.lg.jp/shiryo/detail?id=10495"
IMAGE_URL = "https://kotenseki.city.kariya.lg.jp/shiryo/image?id=234761"

DETAIL = """
<h1 class="pageTittle">虎狼痢治準（ころりちじゅん）</h1>
<table class="shoshiDetailTable">
<tr><th>資料番号</th><td>村上文庫W6203</td></tr>
<tr><th>書名</th><td>虎狼痢治準（ころりちじゅん）</td></tr>
<tr><th>著者</th><td>緒方／洪庵（おがた／こうあん）訳</td></tr>
<tr><th>刊行年</th><td>安政5年</td></tr>
<tr><th>出版事項</th><td>江戸</td></tr>
<tr><th>数量</th><td>2冊</td></tr>
<tr><th>寸法</th><td>27.0×17.9</td></tr>
<tr><th>刊写</th><td>写</td></tr>
<tr><th>書誌を閲覧する</th><td><ul>
<li data-id="234761"><a href="/shiryo/image?id=234761" target="_blank">1冊目（113）</a></li>
<li data-id="234762"><a href="/shiryo/image?id=234762" target="_blank">2冊目（82）</a></li>
</ul></td></tr>
<tr><th>分類</th><td>医学</td></tr>
<tr><th>備考</th><td>86冊目1<br>巻末に墨書有</td></tr>
</table>
<a href="/shiryo/detail?id=1">関連する別書</a>
"""

IMAGE_ONE = """
<html><body><h1>虎狼痢治準（ころりちじゅん）</h1><img data-src="/assets/img/logo.png">
<img data-src="/images/shiryo/W/W6203_001/W6203_001_000001.jpg">
<img data-src="/images/shiryo/W/W6203_001/W6203_001_000002.jpg">
</body></html>
"""

IMAGE_TWO = """
<html><body>
<img data-src="/images/shiryo/W/W6203_001/W6203_001_000003.jpg">
</body></html>
"""


class TestKariyaUrl:
    @pytest.mark.parametrize("url,expected", [
        (DETAIL_URL, "10495"),
        (IMAGE_URL, "image:234761"),
    ])
    def test_detail_and_single_fascicle_urls(self, url, expected):
        assert KariyaAdapter().extract_book_id(url) == expected

    def test_site_is_discovered(self):
        assert AdapterRegistry.get_for_url(DETAIL_URL) is KariyaAdapter

    def test_non_detail_url_is_rejected_with_helpful_message(self):
        with pytest.raises(MetadataExtractionError, match="shiryo/detail"):
            KariyaAdapter().extract_book_id(
                "https://kotenseki.city.kariya.lg.jp/shiryo/list"
            )


def test_parse_volume_links_ignores_related_titles_and_keeps_order():
    volumes = KariyaAdapter._parse_volume_links(DETAIL)
    assert [v["id"] for v in volumes] == ["234761", "234762"]
    assert [v["label"] for v in volumes] == ["1冊目（113）", "2冊目（82）"]
    assert [v["count"] for v in volumes] == [113, 82]


@pytest.mark.asyncio
async def test_metadata_from_kariya_detail_page():
    adapter = KariyaAdapter()
    adapter._html_cache[DETAIL_URL] = DETAIL
    metadata = await adapter.get_metadata("10495")
    assert metadata.title == "虎狼痢治準（ころりちじゅん）"
    assert metadata.call_number == "村上文庫W6203"
    assert metadata.creators[0].name == "緒方／洪庵（おがた／こうあん）訳"
    assert metadata.date == "安政5年"
    assert metadata.category == "医学"
    assert metadata.binding == "写"
    assert metadata.notes == ["86冊目1", "巻末に墨書有"]
    assert metadata.volumes == 2
    assert metadata.pages == 195
    assert metadata.collection_unit == "刈谷市中央図書館"


@pytest.mark.asyncio
async def test_image_list_follows_fascicle_order_and_global_filename_order():
    adapter = KariyaAdapter()
    adapter._volume_cache["10495"] = [
        {"id": "234761", "label": "1冊目（2）", "count": 2},
        {"id": "234762", "label": "2冊目（1）", "count": 1},
    ]
    adapter._html_cache[IMAGE_URL] = IMAGE_ONE
    adapter._html_cache[
        "https://kotenseki.city.kariya.lg.jp/shiryo/image?id=234762"
    ] = IMAGE_TWO

    items = await adapter.get_image_list("10495")

    assert [item.url.rsplit("/", 1)[-1] for item in items] == [
        "W6203_001_000001.jpg",
        "W6203_001_000002.jpg",
        "W6203_001_000003.jpg",
    ]
    assert [item.filename for item in items] == [
        "0001_1冊目-001.jpg",
        "0002_1冊目-002.jpg",
        "0003_2冊目-001.jpg",
    ]
    assert [item.volume for item in items] == ["0001", "0001", "0002"]
    assert [item.order for item in items] == [1, 2, 3]
    assert all(item.resource_type.value == "image" for item in items)


@pytest.mark.asyncio
async def test_single_image_page_is_treated_as_one_fascicle():
    adapter = KariyaAdapter()
    adapter._html_cache[IMAGE_URL] = IMAGE_ONE
    metadata = await adapter.get_metadata("image:234761")
    items = await adapter.get_image_list("image:234761")
    assert metadata.title == "虎狼痢治準（ころりちじゅん）"
    assert metadata.volumes == 1
    assert len(items) == 2
    assert {item.volume for item in items} == {"0001"}
