# Technology Intelligence Platform — Project Specification

**Trạng thái:** Ý tưởng / MVP đề xuất  
**Mục tiêu:** Xây dựng nền tảng tổng hợp và phát hiện xu hướng công nghệ, AI, Data Science và Software Engineering từ nhiều nguồn dữ liệu.

## 1. Phạm vi sản phẩm

- Tổng hợp repository, paper khoa học, AI model, dataset và bài viết kỹ thuật.
- Tìm kiếm theo từ khóa, chủ đề, nguồn, thời gian; semantic search ở Phase 3.
- Theo dõi tốc độ tăng trưởng stars, upvotes, points và các chỉ số cộng đồng; lưu lịch sử từ ngày chạy đầu tiên.
- Liên kết paper với repository triển khai, bài thảo luận và bài viết kỹ thuật có liên quan.
- Cung cấp dashboard và bảng xếp hạng trending; bản tin cá nhân hóa ở Phase 3.

**Ngoài phạm vi MVP:** tài khoản người dùng/auth, cá nhân hóa, semantic search, tải toàn văn PDF.

## 2. Nguồn dữ liệu

| Nguồn | Phase | Phương thức thu thập | Dữ liệu chính | Chu kỳ | Thời gian theo dõi metric |
|---|---|---|---|---|---|
| GitHub | 1 | [Search API](https://docs.github.com/en/rest/search/search) để discovery; GraphQL để refresh (~100 repo/request) | Repo, topics, stars, forks | 6h discovery / 6h refresh | Đến khi Δstars 7 ngày < 10 (ngưỡng cấu hình, mặc định 10); chỉ xét sau ≥ 7 ngày theo dõi |
| Hacker News | 1 | [Firebase API](https://github.com/HackerNews/API), tối đa top 500 story để discovery | Stories, URL, metrics `points`/`comments` | 15 phút | Chỉ ghi story đăng chưa đủ 48h; dừng theo dõi khi đủ 48h |
| HF Daily Papers | 1 | HTTP API `/api/daily_papers` qua httpx | arXiv ID, upvotes, comments | 4h, phút 30 UTC | 7 ngày |
| arXiv | 1: tra theo ID · 2: theo category | API (`id_list`); [RSS](https://info.arxiv.org/help/rss.html) theo category; OAI-PMH cho backfill | Abstract, authors, categories, comment | Tra ID: khi có paper mới từ HF · Category: 06:10 UTC T2–T6, sau giờ công bố · Backfill: chạy tay | Không có metric |
| HF models/datasets | 2 | httpx `/api/models`, `/api/datasets`; giữ payload gốc trong `metadata` | Model, dataset, likes, downloads, tag `arxiv:` | 24h, 02:00 UTC | Khi còn trong top hoặc kết quả theo paper |
| Engineering Blogs | 2 | httpx + feedparser đọc RSS/Atom, conditional GET với ETag/Last-Modified | Tiêu đề, tóm tắt ≤ 500 ký tự, tác giả, URL; không lưu toàn văn | Mỗi giờ, phút 20 UTC | Không có metric |
| OpenReview | 3 | [Python SDK v2](https://docs.openreview.net/) | Paper, review, decision công khai | Theo venue, khi có đợt submission/review/decision | Không có metric |

GitHub: baseline là snapshot `stars` mới nhất tại hoặc trước mốc now − 7 ngày;
Δstars = stars hiện tại − baseline. Không có baseline thì tiếp tục theo dõi.
Chỉ dừng khi Δstars < ngưỡng và đã theo dõi ≥ 7 ngày, tính từ
`coalesce(tracking_started_at, first_seen_at)`. Dừng theo dõi chỉ loại repo khỏi
refresh; discovery vẫn cập nhật repo đã dừng nếu repo còn trong cửa sổ tạo mới
30 ngày. Khi repo được nhắc lại ở nguồn khác, resolver theo dõi lại bằng cách xóa
`tracking_stopped_at` và đặt `tracking_started_at` bằng thời điểm được nhắc lại;
7 ngày theo dõi được tính lại từ mốc này.

**Giới hạn cần tôn trọng:**

- GitHub: REST 5.000 request/giờ; Search API 30 request/phút và tối đa 1.000 kết quả/query → chia query theo khoảng `created:`.
- arXiv: tối đa 1 request/3 giây, một kết nối tại một thời điểm.
- HN Firebase: hiện chưa có rate limit chính thức; vẫn giới hạn concurrency.

Ưu tiên API/SDK/RSS chính thức; chỉ scraping khi cần và được phép. GH Archive (Phase 2) dùng để backfill lịch sử GitHub.

Hacker News: mỗi lần chạy lấy hợp của tối đa 500 ID từ top stories và các story
đang theo dõi, khử trùng ID trước khi fetch. Chỉ ghi item khác null, có
`type = story`, không `dead`/`deleted`, có title khác rỗng và có `time` mới hơn
now − 48h. Story đã rời top vẫn được refresh trong cửa sổ này; cuối mỗi lần chạy,
đặt `tracking_stopped_at` cho record Hacker News đang theo dõi có `metadata.time`
≤ now − 48h. Record thiếu `metadata.time` giữ nguyên; record đã dừng không fetch lại.
Metrics lưu `points` từ `score`, `comments` từ `descendants`, thiếu trường thì bằng 0.
Chỉ nhận diện URL và gọi GitHub resolver khi thấy story lần đầu hoặc URL thay đổi;
URL không đổi thì dùng lại canonical key của document đã gắn, kể cả fallback `url:`
khi repo trả 404/451.

HF Daily Papers: flow `hf-papers-collect` chạy với cron `30 */4 * * *`, đọc đủ
7 ngày UTC từ `seen_at.date() − 6` đến `seen_at.date()`. Mỗi ngày gọi
`/daily_papers?date=YYYY-MM-DD&limit=100&p=N`, bắt đầu `p=0` và lấy trang tiếp
khi đủ 100 item. Lỗi HTTP/JSON ở bất kỳ trang nào làm lượt chạy raise trước khi
ghi dữ liệu. Bỏ ID không khớp `\d{4}\.\d{4,5}` kèm warning; ID trùng chỉ ghi
một record `hf_daily_papers`, giữ nguyên item trong metadata, metrics là
`paper.upvotes` và `numComments` (thiếu bằng 0). Document dùng `arxiv:<id>`;
HF là nguồn phụ nên giữ type/title của document đã có. Sau khi ghi, dừng các
record HF đang theo dõi có `metadata.paper.submittedOnDailyAt` trước ngày đầu
cửa sổ, so chuỗi ISO không cast. Record thiếu trường, đã dừng hoặc nguồn khác
giữ nguyên.

arXiv: chỉ tra paper của lượt này chưa có record `arxiv`, bằng `/query` với
`id_list` và `max_results` bằng số ID, tối đa 100 ID/request. Gọi tuần tự,
`time.sleep(3)` giữa hai request kể cả khi request trước lỗi; HF không chờ trước
request tra ID đầu. Parse Atom lấy ID có version, title, summary, authors, categories,
primary category, comment, published, updated, DOI và journal reference; trường
không có là `None`. Record dùng ID bỏ version, metrics rỗng; document lấy
title/summary gộp khoảng trắng, categories theo thứ tự và published từ arXiv.
Lỗi HTTP/XML bỏ cả batch kèm warning; bỏ entry lỗi hoặc ID không được trả về,
tra lại ở lượt sau. Paper đã có record arXiv không tra lại.

Liên kết code: paper tra arXiv thành công lấy link theo thứ tự summary, comment,
rồi `paper.githubRepo` của HF; trong mỗi text giữ thứ tự xuất hiện, bỏ trùng
theo `GitHubRepoRef`. Nhận link GitHub có hoặc không có scheme/`www.`, bỏ dấu
chấm cuối tên repo; qua `key_for_url` để chuẩn hóa chữ thường, bỏ `.git` và owner
dành riêng, không nhận gist hay URL không phải repo. Mỗi link đi qua GitHub
resolver; tạo `has_code` với confidence 1.0, `found_in_record_id` là record arXiv
nếu link có trong arXiv, nếu không là record HF. Relation đã có giữ nguyên.
Paper đã có record arXiv chỉ resolve `githubRepo` khác rỗng và khác giá trị HF
trước lượt này (đọc trước khi ghi), kể cả lần đầu xuất hiện trên HF.
Repo trả 404/451 chỉ bỏ link. Lỗi HTTP khác khi xử lý paper mới bỏ toàn bộ record
arXiv và relation của paper đó, giữ repo đã resolve thành công, log ID paper/repo
và tra lại lượt sau; với paper đã có arXiv, chỉ log và bỏ link, chờ `githubRepo`
đổi lần nữa. Commit trước mọi HTTP, sau mỗi repo và sau mỗi paper arXiv.

arXiv theo category: flow `arxiv-category-collect` chạy với cron `10 6 * * 1-5`,
đọc tuần tự `https://rss.arxiv.org/rss/<category>` theo thứ tự cs.AI, cs.LG,
cs.CL, cs.CV, cs.SE, stat.ML. Chỉ nhận item có `arxiv:announce_type` là `new`
hoặc `cross`; bỏ các loại khác không log. ID lấy từ `guid` đã strip, khớp toàn
bộ `oai:arXiv.org:(\d{4}\.\d{4,5})v\d+`, bỏ version; ID không hợp lệ (kể cả
ID kiểu cũ) bị bỏ kèm warning và không tính vào checkpoint. Đọc đủ sáu feed
trước mọi ghi DB; lỗi HTTP/XML ở bất kỳ feed nào làm lượt chạy raise, không ghi
và không tra ID. Khử trùng trong từng feed rồi gộp theo thứ tự category và item,
giữ lần xuất hiện đầu; mỗi paper chỉ tra và ghi một lần. Hàm trả số ID phân biệt.
Metadata tra qua `id_list` vì RSS không có comment; dùng chung code ghi paper
và liên kết GitHub với HF. RSS và `id_list` cùng tính vào giới hạn một kết nối,
`time.sleep(3)` giữa mọi cặp request arXiv liên tiếp, kể cả sau request lỗi;
không chờ trước RSS đầu, có chờ trước `id_list` đầu sau sáu RSS.

Cuối lượt chạy, mỗi category kiểm tra bằng một query các ID của feed đã có
record `arxiv` (kể cả từ HF). Đủ hết thì lưu checkpoint `source=arxiv`,
`scope=rss:<category>`, `last_success_at=seen_at` rồi commit; feed rỗng vẫn lưu.
Cursor là ngày từ `channel/pubDate` qua `parsedate_to_datetime(...).date().isoformat()`,
giữ múi giờ feed; thiếu hoặc parse lỗi `ValueError`/`TypeError` thì `None`.
Còn thiếu paper thì giữ nguyên checkpoint cũ và warning category cùng số paper
thiếu. Feed chỉ giữ ngày hiện tại: paper thiếu do resolver lỗi hoặc thiếu entry
chỉ được thử lại bằng chạy tay trong cùng ngày; flow `arxiv-backfill` lấp khoảng
trống từ checkpoint. Chạy lại cùng ngày không tạo bản trùng.

arXiv backfill: flow `arxiv-backfill` chạy tay trong Prefect UI, không lịch, không
task hay retry của Prefect; nhận `from_date`, `until_date` và `categories` tùy chọn
(mặc định sáu category trên). Từ chối cửa sổ đảo ngày hoặc category ngoài danh sách
trước mọi request; category trùng chỉ xử lý một lần, giữ thứ tự caller. Mỗi category
gọi tuần tự `GET https://oaipmh.arxiv.org/oai` với `verb=ListRecords`,
`metadataPrefix=arXiv`, set dạng `cs:cs:AI` hoặc `stat:stat:ML` và cửa sổ datestamp
`from`/`until` bao gồm hai đầu (có cả paper cũ vừa sửa). Trang tiếp chỉ gửi `verb`
và `resumptionToken` nguyên văn. Chỉ đọc header trong namespace OAI; bỏ header
`status="deleted"` không log, nhận identifier đã strip khớp toàn bộ
`oai:arXiv.org:(\d{4}\.\d{4,5})`, bỏ ID khác kèm warning. Hàm trả số ID hợp lệ
phân biệt đã đọc, kể cả paper đã có. Metadata tra qua `id_list` vì OAI `arXiv`
không có ngày v1; dùng chung `write_papers` và liên kết GitHub, bỏ paper đã có record
`arxiv`, chỉ thu metadata, không tải PDF.

Sau khi ghi mỗi trang, lưu checkpoint `source=arxiv`,
`scope=oai:<category>:<from>:<until>`, cursor là token rồi commit; token rỗng hoặc
không có thì lưu `None`. Lượt sau tiếp từ token đã lưu; cửa sổ đã xong quét lại từ
đầu để lấp paper thiếu. Batch lỗi, thiếu entry hoặc resolver lỗi vẫn cho trang qua,
warning category cùng số paper còn thiếu sau ghi; hết mọi category mà tổng thiếu
khác 0 thì raise `RuntimeError` có tổng và "missing papers", giữ mọi checkpoint
đã lưu để người chạy biết chạy lại cửa sổ.

Gọi `raise_for_status()` trước parse XML. Lỗi OAI HTTP 200 `noRecordsMatch` kết thúc
category với cursor `None`, kể cả request token. `badResumptionToken` từ checkpoint
thì warning category và bắt đầu lại cửa sổ một lần; token của lượt hiện tại hoặc mã
OAI khác thì raise `RuntimeError` kèm mã. Lỗi HTTP khác và XML hỏng làm lượt chạy
raise, giữ checkpoint trang trước và không chạy category sau. OAI và `id_list`
chạy tuần tự, `time.sleep(3)` trước mọi request arXiv trừ request đầu của lượt.
OAI trả 503/429 thì gửi lại đúng request tối đa năm lần: chờ
`max(3, Retry-After)` giây nếu header là số nguyên giây, ngược lại 30 giây; lần chờ
này thay cho chờ 3 giây. Phản hồi bận thứ sáu raise `httpx.HTTPStatusError`.

HF Hub: flow `hf-hub-collect` chạy mỗi 24h lúc 02:00 UTC, dùng httpx thay cho
SDK `huggingface_hub` để giữ payload API gốc trong `source_records.metadata`.
Đọc một trang top 1.000 theo likes rồi downloads cho model, sau đó dataset;
không theo link phân trang. Với mỗi ID HF Daily Papers đang theo dõi, sắp tăng
dần, đọc thêm tối đa năm model và năm dataset theo likes qua `filter=arxiv:<id>`.
Chờ một giây trước mọi request HF trừ request đầu của lượt; giới hạn ẩn danh dùng
chung là 500 request mỗi năm phút. Đọc hết mọi request HF trước mọi ghi DB và tra
arXiv/GitHub; lỗi HTTP hoặc JSON không phải list làm lượt chạy raise, không đổi
record hay trạng thái theo dõi. Item không có `_id` và `id` là chuỗi khác rỗng
bị bỏ kèm warning; khử trùng theo loại và ObjectId, giữ payload lần xuất hiện đầu.
Hàm trả số item hợp lệ phân biệt. Dùng `id` làm title và tạo canonical_url của HF;
published_at lấy từ `createdAt`, thiếu hoặc không hợp lệ thì NULL. Description
của dataset được gộp khoảng trắng, rỗng thì NULL; model không có description.
Lưu likes và downloads; giá trị thiếu, boolean hoặc không phải số nguyên thì 0.
Topics giữ thứ tự tag thông thường; bỏ phần tử không phải chuỗi, tag có `:` và
các tag hệ thống `endpoints_compatible`, `autotrain_compatible`,
`text-generation-inference`, `text-embeddings-inference`, `eval-results`,
`model-index`, `custom_code` sau khi bỏ khoảng trắng hai đầu và chuẩn hóa chữ thường.
Upsert item rồi commit; dừng theo dõi record HF Hub vắng mặt, theo dõi lại record
trở lại mà không đổi `tracking_started_at` hay nguồn khác, rồi commit lần nữa.
Chỉ nhận tag khớp toàn bộ `arxiv:(\d{4}\.\d{4,5})(?:v\d+)?`, bỏ version và khử
trùng ID theo thứ tự xuất hiện đầu. Paper chưa có record `arxiv` được tra bằng
code ghi arXiv dùng chung; tạo relation model/dataset → paper (`cites`) với
confidence 1, `found_in_record_id` là record HF Hub rồi commit. Document paper
còn thiếu được thử lại ở lượt sau; relation đã có giữ nguyên kể cả khi tag biến mất.
Lỗi khi bổ sung paper/relation vẫn giữ dữ liệu HF đã commit. Chạy lại không tạo
record, relation trùng hay snapshot khi metric không đổi.

Engineering Blogs: flow `blogs-collect` chạy mỗi giờ phút 20 UTC (`20 * * * *`),
đọc tuần tự 52 feed chọn tay trong `techintel/blogs.py`, không chờ giữa các feed.
httpx dùng timeout 30 giây, theo redirect và User-Agent `techintel/0.1`;
feedparser chỉ parse nội dung phản hồi. Mỗi feed lưu checkpoint `source=blog`,
`scope=<URL feed>`, cursor JSON có đúng `etag` và `last_modified` từ header 200
(thiếu thì `null`). Lượt sau gửi `If-None-Match`/`If-Modified-Since` tương ứng;
304 không parse hay ghi bài, chỉ cập nhật `last_success_at` rồi commit. Lỗi HTTP
hoặc feed `bozo` không có entry được warning kèm URL và bỏ qua, giữ checkpoint;
feed hợp lệ rỗng vẫn lưu checkpoint. Mọi feed đều lỗi thì raise `RuntimeError`;
lỗi DB không bị bắt. Biến `PREFECT_LOGGING_EXTRA_LOGGERS=techintel` ở worker đưa
warning collector lên log flow run trên Prefect.

Entry phải có link tuyệt đối `http(s)://` sau strip và title khác rỗng sau gộp
khoảng trắng; entry sai bị warning và bỏ, không chặn checkpoint. Khử trùng URL
chuẩn hóa trong feed, giữ lần đầu. Chỉ ghi bài chưa có record `blog` với
`external_id=normalize_url(link)`; bài đã có bỏ qua cả upsert và tra link, nên URL
trùng giữa feed chỉ ghi ở feed đầu. Document luôn dùng `url_key(link)`, type
`article`, title đã gộp khoảng trắng, canonical_url là link đã strip, topics rỗng;
ngày đăng từ `published_parsed`, thiếu thì `updated_parsed`, gắn UTC, thiếu cả hai
thì `None`. Description lấy summary, thiếu thì content đầu tiên, bỏ HTML, giải mã
entity và gộp khoảng trắng; quá 500 ký tự thì `text[:499].rstrip() + "…"`, rỗng
thì `None`. Record có metrics rỗng và metadata chỉ gồm `blog`, `feed`, `id`,
`link`, `title`, `author`, `published`, `updated`; trường thiếu là `None`, link/title
đã chuẩn hóa, trường còn lại giữ chuỗi feedparser. Không lưu summary/content gốc.

Trích chỉ `href` của thẻ `<a>` trong summary rồi từng content bằng `html.parser`,
chỉ nhận URL tuyệt đối HTTP(S), qua `key_for_url`; bỏ URL lỗi, ảnh, URL dạng chữ
và owner GitHub dành riêng. Khử trùng repo/paper theo thứ tự xuất hiện. Trước khi
ghi mỗi bài mới, commit rồi gọi GitHub resolver cho từng repo; repo 404/451 bị bỏ,
repo đã dừng được theo dõi lại. Lỗi HTTP khác rollback, warning và bỏ bài đó, giữ
checkpoint feed để lượt sau thử lại; repo đã resolve trước đó vẫn được giữ.
Sau upsert bài, tạo relation bài → repo `mentions`, confidence 1.0,
`found_in_record_id` là record blog, không ghi đè relation đã có; commit mỗi bài.
Feed hoàn thành không có bài bị bỏ vì lỗi GitHub thì lưu cursor mới rồi commit;
nếu có thì warning và giữ checkpoint cũ.

Cuối lượt, gom ID paper được nhắc trong bài mới theo thứ tự nhắc đầu; ID chưa có
record `arxiv` được tra một lần qua `arxiv.write_papers(..., sleep_first=False)`.
Với mỗi cặp bài/paper đã có document `arxiv:<id>`, tạo `mentions` như với repo
rồi commit. Paper lỗi hoặc thiếu entry bị bỏ, không raise và không thử lại cho
bài đó ở lượt sau. Hàm collect trả số bài mới đã ghi; chạy lại không tạo bản trùng.

### Phạm vi dữ liệu và khối lượng ước tính

| Nguồn | Phạm vi thu thập ban đầu | Đang theo dõi |
|---|---|---|
| GitHub | Repo tạo trong 30 ngày gần nhất có ≥ 50 stars, cộng repo được nhắc trên HN/HF/arXiv/blog | ~5.000 repo |
| Hacker News | Top 500 stories, chỉ ghi story đăng chưa đủ 48h | ~500 story (ước tính); tiếp tục refresh khi rời top, dừng sau 48h |
| HF Daily Papers | Toàn bộ (vài chục bài/ngày) | ~200 paper |
| arXiv (Phase 2) | cs.AI, cs.LG, cs.CL, cs.CV, cs.SE, stat.ML | Hàng trăm paper mới/ngày |
| HF models/datasets (Phase 2) | Top 1.000 theo likes/downloads, cộng repo có tag `arxiv:`; hợp hai danh sách top cho mỗi loại, thêm tối đa năm model và năm dataset theo likes cho mỗi paper HF Daily Papers đang theo dõi | Đo được ~1.700 model + ~1.800 dataset, cộng kết quả theo paper |
| Engineering Blogs (Phase 2) | 52 feed chọn tay, ~4.500 bài và ~400 repo GitHub lượt đầu | Chỉ ghi bài mới, không theo dõi metric |

Snapshot Phase 1, mức tối đa: GitHub 5.000 repo × 2 metric × 4 lần/ngày = 40k; HN 500 × 2 × 96 = 96k; HF ~3k → ~140k dòng/ngày, ~50 triệu dòng/năm trước khi bỏ giá trị không đổi. Một instance Postgres đủ; partition `metric_snapshots` theo tháng khi bảng vượt ~100 triệu dòng.

Các con số trên là giả định ban đầu; đo lại sau 1 tuần chạy thật.

## 3. Kiến trúc hệ thống

```mermaid
flowchart TD
    S[Prefect Scheduler] --> W[Python Workers]
    W <-->|HTTP / SDK / RSS| E[External Data Sources]
    W -->|validate · normalize · link · upsert| D[(PostgreSQL)]
    D <--> A[FastAPI]
    A <--> F[Next.js Dashboard]
```

| Thành phần | Trách nhiệm | Input → Output |
|---|---|---|
| Prefect Scheduler / Orchestrator | Lập lịch, retry, lưu lịch sử chạy, lỗi và log | Schedule / tham số → flow run |
| Python Workers | Gọi API, phân trang, rate limit; validate, chuẩn hóa, dedup, trích liên kết, upsert | Job parameters → normalized records |
| PostgreSQL | Dữ liệu chuẩn hóa, payload gốc (JSONB), lịch sử metric, full-text search | Normalized records → query results |
| FastAPI | API tìm kiếm, trending, chi tiết document; MVP không có user/auth | Client request → JSON response |
| Next.js | Giao diện khám phá và theo dõi công nghệ | API response → UI |

**Quyết định kiến trúc:** Python cho API và pipeline, chung codebase nhưng tách tiến trình API server và data worker. Không cần NestJS. Prefect quản lý workflow và là nơi xem lịch sử chạy/lỗi, nên không có bảng `collection_runs` riêng. Payload gốc giữ trong Postgres (JSONB); Object Storage chỉ thêm khi cần lưu PDF/HTML khối lượng lớn. Redis + Celery chỉ bổ sung nếu cần hàng đợi background jobs độc lập; Redis Queue khi được sử dụng chỉ chứa task payload, không phải kho dữ liệu.

## 4. Data pipeline

Hai loại job, mỗi nguồn có lịch riêng:

- **Discovery:** tìm bản ghi mới. Phase 1 đọc lại cửa sổ chồng lấn (vd 2 ngày gần nhất) rồi upsert, không cần checkpoint. arXiv RSS dùng checkpoint riêng cho từng category; arXiv OAI-PMH dùng checkpoint `oai:<category>:<from>:<until>` sau mỗi trang. Engineering Blogs dùng checkpoint `source=blog`, `scope=<URL feed>` cho ETag/Last-Modified. GH Archive ở Phase 2 sẽ dùng checkpoint cho backfill.
- **Refresh:** cập nhật metric cho các bản ghi còn trong thời gian theo dõi (cột cuối bảng nguồn ở mục 2).

1. Prefect kích hoạt job theo lịch hoặc chạy tay (kèm tham số khi backfill).
2. Discovery tải bản ghi mới; parse, validate, giữ payload gốc trong `source_records.metadata` (blog chỉ giữ metadata chọn lọc, không lưu toàn văn).
3. Chuẩn hóa, tính `canonical_key`, upsert document và source record.
4. Trích liên kết theo ID/URL (mục 5); repo GitHub mới được nhắc tới tự vào danh sách theo dõi.
5. Refresh đọc metric hiện tại, cập nhật `source_records.metrics`, ghi snapshot khi giá trị đổi.
6. Refresh materialized view `trending_scores` (mục 6).
7. FastAPI truy vấn database để phục vụ frontend.

Phase 3 thêm: embedding, topic clustering, liên kết khi không có ID.

Yêu cầu: retry/backoff, timeout, rate limit theo nguồn, idempotency, logs, theo dõi lỗi và hỗ trợ backfill. Không tải toàn bộ PDF mặc định.

## 5. Data model tối thiểu

| Bảng | Nội dung |
|---|---|
| documents | id, canonical_key UNIQUE, type, title, description/abstract, canonical_url, topics text[], published_at, updated_at, search_vector |
| source_records | id, document_id, source, external_id, source_url, metadata JSONB (payload gốc), metrics JSONB (giá trị mới nhất), first_seen_at, last_seen_at, tracking_started_at, tracking_stopped_at; unique(source, external_id) |
| metric_snapshots | source_record_id, metric_name, collected_at, value bigint; PK(source_record_id, metric_name, collected_at) |
| document_relations | from_document_id, to_document_id, relation_type, confidence real, found_in_record_id; PK(from_document_id, to_document_id, relation_type) |
| checkpoints | source text, scope text, cursor text NULL, last_success_at timestamptz NOT NULL; PK(source, scope) |
| embeddings (Phase 3) | document_id, model, vector |

- Các giá trị được ràng buộc bằng `text` + `CHECK`: `documents.type` ∈ {`repo`, `paper`, `story`, `link`}; `source_records.source` ∈ {`github`, `hackernews`, `hf_daily_papers`, `arxiv`}; `document_relations.relation_type` ∈ {`has_code`} trong Phase 1. HF Hub bổ sung `model`, `dataset` vào `documents.type`, `hf_hub` vào `source_records.source` và `cites` vào `document_relations.relation_type`. Engineering Blogs bổ sung `article`, `blog`, `mentions` vào cuối ba CHECK tương ứng; không đổi view trending. Downgrade khôi phục CHECK cũ và lỗi nếu đã có giá trị mới, không xóa dữ liệu.
- `checkpoints.source` không có CHECK; `scope` theo từng nguồn (`rss:<category>` cho arXiv RSS; `oai:<category>:<from>:<until>` cho OAI-PMH, cursor = resumptionToken, `None` = cửa sổ xong; URL feed cho blog, cursor JSON `{"etag": ..., "last_modified": ...}`). Đọc bằng `session.get(Checkpoint, (source, scope))`; ghi bằng `save_checkpoint(session, source, scope, cursor, success_at)`, upsert cả cursor và last_success_at trong transaction của caller, không commit.
- `topics`: tag có sẵn của nguồn (GitHub topics, arXiv categories, HF tags), chuẩn hóa chữ thường, bỏ khoảng trắng hai đầu và trùng lặp, giữ thứ tự; GIN index.
- `search_vector`: `tsvector` generated column lưu bằng `STORED`, cấu hình `english`, title trọng số A + description trọng số B (NULL thay bằng chuỗi rỗng), GIN index. Keyword search chạy bằng Postgres, không cần Elasticsearch.
- `metric_snapshots`: lần đầu ghi mọi metric; các lần sau so với `source_records.metrics` trước cập nhật, chỉ ghi metric mới hoặc đổi giá trị. `collected_at` bằng `seen_at` do caller truyền. Metrics mới được merge JSONB vào giá trị cũ; metric vắng mặt vẫn được giữ. Stars/points/upvotes luôn lưu theo thời gian, không chỉ ghi đè giá trị cuối. Dashboard đọc `source_records.metrics`, không quét chuỗi thời gian.
- `first_seen_at` dùng cho mục "mới phát hiện" và để đo hệ thống phát hiện sớm hơn nguồn khác bao lâu. Độ mới dữ liệu của mỗi nguồn = `max(last_seen_at)`.
- `tracking_stopped_at`: NULL nghĩa là đang theo dõi. Refresh dùng partial index trên `(source) WHERE tracking_stopped_at IS NULL`; collector đặt/xóa cột này, upsert không thay đổi nó. `document_id` có index riêng.
- `tracking_started_at`: `timestamptz` NULL, không có default và không backfill. Chỉ resolver đặt cột này khi theo dõi lại repo đã dừng; khi NULL, thời gian theo dõi tính từ `first_seen_at`. Upsert không thay đổi cột này.
- Nguồn chính (`repo` → `github`, `paper` → `arxiv`) ghi đè type, title, description, canonical_url, topics và published_at. Nguồn phụ chỉ điền description/published_at khi NULL và topics khi rỗng; tiêu đề do nguồn phụ tạo được giữ tới khi nguồn chính đến. `story`/`link` không có nguồn chính. `documents.updated_at` chỉ đổi khi giá trị thực sự thay đổi; canonical_url do caller truyền. `HOME_SOURCE` bổ sung `model`/`dataset` → `hf_hub`; HF Hub ghi đè cả khi model/dataset đổi tên. `HOME_SOURCE` thêm `article` → `blog`: bài blog cập nhật type/title/description của document `link` do HN tạo trước với cùng URL.

### Quy tắc dedup và liên kết

| Thực thể | `canonical_key` |
|---|---|
| GitHub repo | `github:<repo_id>`: id dạng số; không dùng `owner/name` vì đổi tên/chuyển owner sẽ sinh bản trùng và đứt lịch sử |
| Paper (arXiv, HF Daily Papers) | `arxiv:<id>` bỏ version (`2401.12345v2` → `2401.12345`) |
| HF model / dataset | `hf_model:<_id>` / `hf_dataset:<_id>`: ObjectId ổn định của HF; không dùng `owner/name` vì thay đổi khi đổi tên |
| HN post không có URL | `hn:<item_id>` |
| Còn lại | `url:<url chuẩn hóa>`: https, host chữ thường, bỏ `www.`, cổng mặc định `:443`/`:80`, fragment, `utm_*` và dấu `/` cuối; giữ thứ tự query và các tracker khác |

- Cùng một thực thể → nhiều `source_records` chung 1 document. HN story gắn vào document của URL nó trỏ tới, nên points/comments của story tính cho item đó.
- `document_relations` chỉ dành cho 2 thực thể khác nhau (`CHECK from_document_id <> to_document_id`); `confidence` trong [0, 1], bằng 1 khi lấy từ ID/URL. Các khóa ngoại không cascade.
- Không gộp chỉ vì tiêu đề tương tự.

Liên kết lấy được ngay ở MVP:

| Tín hiệu | Kết quả |
|---|---|
| URL của HN story trỏ tới `github.com`, `arxiv.org`, `huggingface.co` | Story gắn vào document đó |
| HF Daily Papers | Document `arxiv:<id>`, dùng chung với arXiv |
| Link GitHub trong abstract/comment arXiv | Relation paper → repo (`has_code`) |
| `paper.githubRepo` của HF Daily Papers | Relation paper → repo (`has_code`) |
| Tag `arxiv:<id>` của HF model/dataset (Phase 2) | Relation model → paper (`cites`); áp dụng cả dataset → paper, confidence 1, `found_in_record_id` là record HF Hub |
| Link GitHub/arXiv trong bài blog | Relation bài → repo/paper (`mentions`), confidence 1, `found_in_record_id` là record blog |

## 6. Trending score

Tính bằng SQL vào materialized view `trending_scores`, có dữ liệu ngay khi migration tạo view và unique index `(period, document_id)` để refresh đồng thời; không cần service riêng.

1. Chỉ số chính: `github` → `stars`, `hackernews` → `points`, `hf_daily_papers` → `upvotes`. HF Hub bổ sung `hf_hub` → `likes`. Bỏ nguồn khác, metric khác và record thiếu metric chính hoặc metric không phải số. Trạng thái dừng theo dõi không ảnh hưởng. `downloads` của HF Hub không tham gia trending.
2. Δ trong cửa sổ w (`24h`, `7d`) = giá trị hiện tại trong `source_records.metrics` − baseline tại mốc t = `now()` lúc refresh − w. Xét baseline theo thứ tự:
   - Thời điểm đăng > t: baseline = 0, kể cả khi không có snapshot. Thời điểm đăng lấy từ metadata theo nguồn: GitHub `created_at` (ISO), HN `time` (unix giây dạng số), HF `paper.submittedOnDailyAt` (ISO). HF Hub bổ sung `createdAt` (ISO). Thiếu hoặc không hợp lệ thì coi là NULL và xét snapshot; ISO chỉ ép kiểu khi khớp `^\d{4}-\d\d-\d\d` và hợp lệ, HN chỉ khi JSON là số. Dữ liệu nguồn không được làm refresh lỗi.
   - Có snapshot tại hoặc trước t: baseline = giá trị snapshot mới nhất ≤ t.
   - Không có snapshot ≤ t: baseline = snapshot sớm nhất, áp dụng cho mọi nguồn phát hiện sau mốc, không chỉ repo.
   - Không có snapshot nào và không thuộc trường hợp đăng sau mốc: Δ = 0.
3. Chỉ giữ record có Δ > 0. Percentile p = `cume_dist()` theo Δ tăng dần trong cùng nguồn, cùng cửa sổ: số record có Δ ≤ Δ của nó chia cho tổng số record có Δ > 0. Δ bằng nhau cùng p, p ∈ (0, 1]. Chấp nhận việc nguồn ít record tăng trưởng cho p cao dễ dãi: một record thì p = 1.
4. Mỗi document và cửa sổ lấy record có p cao nhất của mỗi nguồn (hòa thì id record nhỏ nhất), điểm = tổng các p đó; không có Δ > 0 thì không có dòng. `signals` gồm `{source, metric, delta, percentile}` của các record được chọn, sắp theo nguồn.
5. Gọi `trending.refresh()` sau khi đóng client ở cuối cả tám flow `github-discovery`, `github-refresh`, `hackernews-collect`, `hf-papers-collect`, `arxiv-category-collect`, `arxiv-backfill`, `hf-hub-collect`, `blogs-collect`: chạy `REFRESH MATERIALIZED VIEW CONCURRENTLY trending_scores` rồi commit. Collector lỗi thì không refresh; refresh lỗi thì flow lỗi. Hai lần refresh đồng thời chờ nhau qua lock EXCLUSIVE. Dữ liệu mới chỉ xuất hiện trong trending sau lần refresh tiếp theo.
6. API `GET /trending?window=24h|7d` (mặc định `24h`) lọc theo nguồn signal và topic chuẩn hóa như `/documents`, phân trang, sắp theo điểm giảm dần rồi document id giảm dần. Lọc nguồn vẫn giữ điểm và signals của mọi nguồn; `sources` liệt kê mọi nguồn của document.

Migration đổi cột `source_records`/`metric_snapshots` mà view dùng phải drop và tạo lại view.

## 7. Technology stack

- **Frontend:** Next.js / React.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic.
- **Collection:** httpx (HF Hub gọi HTTP API, không dùng SDK), asyncio, feedparser, arxiv, openreview-py, Trafilatura.
- **Processing:** Python.
- **Orchestration:** Prefect.
- **Storage:** PostgreSQL (full-text search: `tsvector` + GIN); pgvector ở Phase 3.
- **Quality & deployment:** pytest, uv, Docker Compose.
- **Tùy chọn, chỉ thêm khi số liệu cho thấy cần:** Polars/DuckDB, MinIO/S3, Redis/Celery, Kafka.

## 8. Roadmap và tiêu chí MVP

- **Phase 1 (MVP):** GitHub, Hacker News, HF Daily Papers (tra metadata arXiv theo ID); Prefect + workers; snapshot metric từ ngày đầu; dedup bằng `canonical_key`; liên kết theo ID/URL; trending; dashboard có trang trending, filter nguồn/chủ đề/thời gian, keyword search và trang chi tiết hiện các nguồn đã liên kết.
- **Phase 2:** arXiv theo category, backfill arXiv OAI-PMH và bảng `checkpoints` đã có; HF models/datasets đã lọc và Engineering Blogs đã có; tiếp theo là backfill GH Archive.
- **Phase 3:** Semantic search (pgvector), topic clustering, liên kết khi không có ID, AI summary, daily digest, tài khoản người dùng và bản tin cá nhân hóa, OpenReview theo venue.

MVP hoàn thành khi:

- Collector chạy tự động theo lịch; chạy lại không sinh bản trùng.
- Lịch sử chạy và lỗi xem được trên Prefect.
- Snapshot metric được ghi từ lần chạy đầu tiên.
- API truy vấn được theo nguồn, chủ đề, thời gian và từ khóa.
- Dashboard hiển thị dữ liệu thật đã thu thập, có trang trending và trang chi tiết kèm nguồn liên kết.
- **Tiêu chí giá trị:** ≥ 30% item trong top 50 trending 7 ngày có ≥ 2 nguồn liên kết (ngưỡng ban đầu, chỉnh sau khi đo).

**Giá trị khác biệt dài hạn:** Cross-source Intelligence — phát hiện một công nghệ mới thông qua nghiên cứu, độ quan tâm cộng đồng, triển khai mã nguồn mở và ứng dụng thực tế; thay vì chỉ tổng hợp tin tức.
