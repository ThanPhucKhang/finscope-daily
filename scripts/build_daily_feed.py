import os
import json
import datetime
import feedparser
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

RSS_FEEDS = [
    ("CafeF", "https://cafef.vn/tai-chinh-ngan-hang.rss"),
    ("VnEconomy", "https://vneconomy.vn/tai-chinh.rss"),
    ("Thời báo Tài chính VN", "https://thoibaotaichinhvietnam.vn/rss/ngan-hang-13.rss"),
]

KEYWORDS = [
    "ngân hàng nhà nước", "lãi suất", "tín dụng", "nợ xấu", "nim",
    "hoán đổi ngoại tệ", "fx swap", "omo", "tỷ giá", "basel", "car", "dự phòng"
]

class PracticeQuestion(BaseModel):
    q: str = Field(description="Câu hỏi tình huống Risk Analytics hoặc phân tích BCTC ngân hàng")
    a: str = Field(description="Gợi ý hướng kiểm chứng và lập luận phân tích")

class StorySchema(BaseModel):
    id: str
    category: str = Field(description="Một trong các giá trị: liquidity, policy, credit, nim")
    tag: str
    date: str
    source_name: str
    source_url: str
    media_type: str = Field(description="'image' nếu ảnh og:image hợp lệ, ngược lại 'svg'")
    svg_key: str = Field(description="Chọn 1 trong: fx_swap, policy_2027, npl_gap, nim_squeeze, generic_macro")
    image_url: str
    media_badge: str
    caption: str
    title: str
    summary: str
    verified_facts: list[str] = Field(description="Chỉ liệt kê số liệu, mốc thời gian, phát ngôn có thật trong bài báo")
    causal_chain: list[list[str]] = Field(description="Danh sách 4-5 cặp [Bước truyền dẫn, Giải thích cơ chế]")
    ai_caveat: str = Field(description="Giả thuyết phân tích AI và điều kiện có thể làm kết luận thay đổi")
    risk_analytics: list[list[str]] = Field(description="Danh sách 3 cặp [Khía cạnh rủi ro ngân hàng, Cách đo lường/kiểm chứng]")
    practice_questions: list[PracticeQuestion]
    terms: list[str]

class DailyEdition(BaseModel):
    date: str
    display_date: str
    edition: str
    stories: list[StorySchema]

def check_image_valid(url: str) -> bool:
    if not url or not url.startswith("http"):
        return False
    try:
        r = requests.head(url, timeout=6, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        ctype = r.headers.get("content-type", "").lower()
        return r.status_code == 200 and ctype.startswith("image/")
    except Exception:
        return False

def fetch_candidate_articles(limit: int = 6):
    candidates = []
    for source_name, rss_url in RSS_FEEDS:
        feed = feedparser.parse(rss_url)
        for entry in feed.entries[:15]:
            title = entry.get("title", "")
            summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
            text_blob = f"{title} {summary}".lower()
            if any(kw in text_blob for kw in KEYWORDS):
                link = entry.get("link", "")
                img_url = ""
                try:
                    page = requests.get(link, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
                    soup = BeautifulSoup(page.text, "html.parser")
                    og_img = soup.find("meta", property="og:image")
                    if og_img and og_img.get("content"):
                        candidate_img = og_img["content"].strip()
                        if check_image_valid(candidate_img):
                            img_url = candidate_img
                except Exception:
                    pass
                candidates.append({
                    "source_name": source_name,
                    "title": title,
                    "summary": summary[:800],
                    "url": link,
                    "published": entry.get("published", ""),
                    "valid_image_url": img_url
                })
            if len(candidates) >= limit:
                return candidates
    return candidates

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Thiếu biến môi trường GEMINI_API_KEY")

    now_vn = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    date_iso = now_vn.strftime("%Y-%m-%d")
    date_vn = now_vn.strftime("%d/%m/%Y")

    articles = fetch_candidate_articles(limit=5)
    if not articles:
        print("Không có bài báo mới phù hợp từ khóa hôm nay.")
        return

    client = genai.Client(api_key=api_key)
    prompt = f"""
    Bạn là chuyên gia Risk Analytics ngân hàng tại Việt Nam. Hãy tổng hợp các bài báo thực tế ngày {date_vn} dưới đây thành bản tin FinScope chuẩn JSON.
    Yêu cầu bắt buộc:
    1. Phần `verified_facts`: Chỉ trích xuất số liệu, sự kiện, phát ngôn có thật từ dữ liệu đầu vào; tuyệt đối không suy diễn.
    2. Phần `causal_chain`, `ai_caveat`, `risk_analytics`, `practice_questions`: Phân tích cơ chế truyền dẫn tài chính – ngân hàng (ALM, NIM, LCR, RWA, CAR, Roll Rate, LGD) và đặt câu hỏi tự luyện sắc bén.
    3. Nếu `valid_image_url` rỗng, đặt `media_type` = "svg" và chọn `svg_key` phù hợp nhất; nếu có ảnh hợp lệ, đặt `media_type` = "image" và ghi rõ chú thích nguồn ảnh.

    Dữ liệu bài báo đầu vào:
    {json.dumps(articles, ensure_ascii=False, indent=2)}
    """

        candidate_models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    for m in client.models.list():
        m_name = m.name.replace("models/", "")
        if "flash" in m_name and m_name not in candidate_models:
            candidate_models.append(m_name)

    response = None
    last_err = None
    for model_name in candidate_models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=DailyEdition,
                    temperature=0.2,
                ),
            )
            print(f"Đã gọi thành công model: {model_name}")
            break
        except Exception as e:
            last_err = e
            continue

    if response is None:
        raise RuntimeError(f"Không gọi được model nào. Lỗi cuối: {last_err}")

    )

    edition_data = json.loads(response.text)
    edition_data["date"] = date_iso
    edition_data["display_date"] = date_vn

    os.makedirs("data", exist_ok=True)
    daily_file = f"data/{date_iso}.json"
    with open(daily_file, "w", encoding="utf-8") as f:
        json.dump(edition_data, f, ensure_ascii=False, indent=2)

    with open("data/latest.json", "w", encoding="utf-8") as f:
        json.dump(edition_data, f, ensure_ascii=False, indent=2)

    archive_path = "data/archive_index.json"
    archives = []
    if os.path.exists(archive_path):
        with open(archive_path, "r", encoding="utf-8") as f:
            archives = json.load(f)

    archives = [a for a in archives if a["date"] != date_iso]
    archives.insert(0, {
        "date": date_iso,
        "label": f"{date_vn} ({len(edition_data.get('stories', []))} chủ đề)",
        "file": daily_file
    })
    with open(archive_path, "w", encoding="utf-8") as f:
        json.dump(archives[:60], f, ensure_ascii=False, indent=2)

    print(f"Đã cập nhật thành công bản tin FinScope ngày {date_vn}.")

if __name__ == "__main__":
    main()
