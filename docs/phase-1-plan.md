# Phase 1 (MVP) — Kế hoạch triển khai

Dựa trên [technology-intelligence-spec.md](../technology-intelligence-spec.md). Phase 1 xong khi đạt đủ tiêu chí MVP ở spec mục 8.

## Nguyên tắc sắp thứ tự

- **Deploy collector sớm.** Lịch sử metric chỉ có từ lần chạy đầu tiên, và trending 7 ngày cần ít nhất 7 ngày dữ liệu. Vì vậy GitHub collector lên server ngay khi xong (#4); trending, API và web làm trong lúc dữ liệu đang tích lũy.
- **Mỗi issue là một PR,** đi qua Agent team workflow với plan riêng.
- **Web làm theo lát dọc:** mỗi issue gồm cả API lẫn trang, để xong là demo được ngay.

## Danh sách issue

| # | Issue | Phía | Phụ thuộc | Ước tính thô |
|---|---|---|---|---|
| 1 | Khung dự án | cả hai | — | ~1 ngày |
| 2 | Data model và lõi xử lý | backend | 1 | ~1 ngày |
| 3 | GitHub collector | backend | 2 | ~1,5 ngày |
| 4 | Deploy lên Coolify | hạ tầng | 3 | ~½–1 ngày |
| 5 | Hacker News collector | backend | 3 | ~1 ngày |
| 6 | HF Daily Papers + arXiv theo ID | backend | 3 | ~1 ngày |
| 7 | Tìm kiếm và filter | cả hai | 2 | ~1 ngày |
| 8 | Trending | cả hai | 5, 6 | ~1,5 ngày |
| 9 | Trang chi tiết | cả hai | 7 | ~1 ngày |
| 10 | Đo và chốt MVP | — | ≥ 7 ngày sau #4 | ~½ ngày |

Tổng khoảng 10 ngày làm việc. Mốc #10 sớm nhất là 7 ngày sau khi #4 chạy.

## Cần chuẩn bị trước

- GitHub fine-grained token, chỉ quyền đọc repo public, dùng làm `GITHUB_TOKEN`.
- Server đã cài Coolify, gợi ý ≥ 4 GB RAM. Build Next.js trên server tốn RAM; nếu thiếu thì build image ở GitHub Actions.
- Domain cho web và API.

## Chi tiết từng issue

### 1. Khung dự án

- Monorepo: `backend/` (uv, FastAPI, Pydantic, SQLAlchemy 2, Alembic, Prefect, httpx) và `web/` (Next.js, TypeScript).
- `docker-compose.yml` cho môi trường dev: Postgres, Prefect server.
- Checks backend: ruff, pyright, pytest. Test chạy trên Postgres thật, không dùng SQLite, vì cần `tsvector`, generated column và materialized view.
- Checks web: ESLint, `tsc`, Vitest. Sinh type TypeScript từ OpenAPI của FastAPI (openapi-typescript).
- GitHub Actions chạy toàn bộ checks trên mỗi PR, Postgres chạy dạng service container.
- Có `.env.example`; `.env` nằm trong `.gitignore` vì repo public.

**Xong khi:** `docker compose up` chạy được, `GET /health` trả 200, CI xanh.

### 2. Data model và lõi xử lý

- Migration cho 4 bảng ở spec mục 5: `documents`, `source_records`, `metric_snapshots`, `document_relations`. `search_vector` là generated column, có GIN index; `topics` có GIN index.
- Thêm `source_records.tracking_stopped_at` (NULL nghĩa là đang theo dõi), cùng partial index theo source cho Refresh; đã mô tả ở spec mục 5.
- Hàm `canonical_key` theo bảng quy tắc dedup ở spec mục 5.
- Hàm nhận diện URL: `arxiv.org` và `huggingface.co/papers` cho ra `arxiv:<id>`. `github.com` cho ra `owner/name`, việc đổi sang repo id làm ở #3.
- Upsert document và source record idempotent; chỉ ghi snapshot khi giá trị thay đổi.
- Các file tạo mới: `backend/src/techintel/{models,keys,store}.py`, `backend/migrations/versions/e23be2714e5b_data_model.py`; test tại `backend/tests/{test_keys,test_store}.py`.

**Xong khi:** mỗi quy tắc `canonical_key` có test; chạy upsert 2 lần không sinh bản trùng.

### 3. GitHub collector

- Client gọi REST Search (discovery) và GraphQL (refresh), token lấy từ `GITHUB_TOKEN`, tôn trọng rate limit ở spec mục 2.
- Discovery 6h/lần: repo tạo trong 30 ngày gần nhất, `stars:>=50`. Chia khoảng `created:` sao cho mỗi query dưới 1.000 kết quả.
- Refresh 6h/lần: GraphQL `nodes(ids:)`, 100 repo mỗi request, dùng `node_id` đã lưu lúc discovery.
- Dừng theo dõi khi Δstars 7 ngày < 10, chỉ xét sau ≥ 7 ngày theo dõi (spec mục 2).
- Resolver đổi `owner/name` sang repo id cho các repo được nhắc ở nguồn khác (#5, #6); những repo này tự vào danh sách theo dõi.
- Prefect flow và schedule cho discovery và refresh, có retry và backoff.
- Các file tạo mới: `backend/src/techintel/{github,flows}.py`, `backend/migrations/versions/a4f6c892d701_tracking_started_at.py`; cập nhật `config.py`, `.env.example`, `models.py`, README và spec mục 2/5. Test tại `backend/tests/test_github.py`.

**Xong khi:** chạy tay 2 lần trên Prefect UI không sinh bản trùng, và có snapshot được ghi.

### 4. Deploy lên Coolify

- Tạo resource loại Docker Compose từ repo public; dùng cron polling nhánh `main` mỗi 5 phút để tự deploy khi có SHA mới. Server chỉ truy cập qua Tailscale và nằm sau NAT nên GitHub không gọi được webhook.
- Các service: `postgres` (có volume và backup định kỳ), `prefect-server`, `worker`, `api`, `web`.
- `alembic upgrade head` chạy trước khi `api` và `worker` khởi động.
- Prefect server mặc định không có auth: bật basic auth (`PREFECT_SERVER_API_AUTH_STRING`), hoặc không mở domain public cho Prefect UI.
- Secrets (`GITHUB_TOKEN`, mật khẩu DB) đặt trong Coolify, không đưa vào repo.

**Xong khi:** GitHub collector chạy theo lịch trên server và lịch sử chạy xem được trên Prefect UI. Từ thời điểm này bắt đầu đếm 7 ngày dữ liệu.

### 5. Hacker News collector

- Discovery 15 phút/lần lấy top 500 story (Firebase API); refresh points và comments trong 48h đầu sau khi đăng.
- Gắn story vào document theo URL: `github.com` đi qua resolver ở #3, `arxiv.org` và `huggingface.co/papers` thành `arxiv:<id>`, còn lại thành `url:`. Story không có URL thành `hn:<id>`.
- Giới hạn concurrency, vì Firebase không công bố rate limit.
- Các file tạo mới: `backend/src/techintel/hackernews.py`, `backend/tests/test_hackernews.py`; cập nhật `backend/src/techintel/flows.py` với flow/deployment `hackernews-collect` mỗi 15 phút, README và spec mục 2.

**Xong khi:** story trỏ tới một repo đã có trong DB được gắn vào đúng document của repo đó.

### 6. HF Daily Papers + arXiv theo ID

- HF Daily Papers chạy mỗi 4h tại phút 30 UTC: lấy upvotes và comments, theo dõi 7 ngày, document là `arxiv:<id>`.
- Với paper mới, gọi arXiv `id_list` (gộp nhiều ID mỗi request, tối đa 1 request/3 giây) để lấy abstract, authors, categories, comment.
- Link GitHub trong abstract, comment hoặc `paper.githubRepo` của HF tạo relation `has_code`, và repo đó vào danh sách theo dõi qua resolver ở #3.
- Các file tạo mới: `backend/src/techintel/{arxiv,huggingface}.py`, `backend/tests/test_huggingface.py`; cập nhật `backend/src/techintel/flows.py` với flow/deployment `hf-papers-collect` (`30 */4 * * *`), README và spec mục 2/5.

**Xong khi:** paper có link code hiện relation `has_code` tới đúng repo.

### 7. Tìm kiếm và filter

- API `GET /documents`: filter theo nguồn, topic, khoảng thời gian (`published_at`), từ khóa (`search_vector`), có phân trang.
- Web: trang danh sách có ô tìm kiếm và các filter.

**Xong khi:** tìm được dữ liệu thật trên server theo từng filter.

### 8. Trending

- Materialized view `trending_scores` theo spec mục 6: Δ 24h và 7 ngày, percentile trong từng nguồn, điểm document là tổng p cao nhất của mỗi nguồn.
- Refresh view ở cuối mỗi refresh flow.
- API `GET /trending?window=24h|7d`; web có trang trending, filter theo nguồn và topic.
- Các file backend tạo mới: `backend/migrations/versions/b82dc3710e69_trending_scores.py`, `backend/src/techintel/trending.py`, `backend/src/techintel/api/trending.py`; cập nhật `backend/src/techintel/flows.py`, `backend/src/techintel/api/{documents,main}.py`, `backend/openapi.json`, README và spec mục 6. Test quy tắc T1–T6 tại `backend/tests/test_trending.py`.

**Xong khi:** có test cho các quy tắc Δ ở spec mục 6 (bản ghi đăng sau mốc tính từ 0; repo phát hiện sau mốc tính từ snapshot đầu tiên).

### 9. Trang chi tiết

- API `GET /documents/{id}`: metric mới nhất của từng nguồn, các source record và relation (`has_code`…).
- Web: trang chi tiết có link sang các nguồn đã liên kết; mở được từ trang trending và trang danh sách.
- Các file web tạo mới: `web/src/components/DocumentDetailView.tsx`, `web/src/app/documents/[id]/page.tsx`; cập nhật `backend/src/techintel/api/documents.py`, `backend/openapi.json`, `web/src/lib/api/{documents.ts,schema.d.ts}`, `web/src/components/{DocumentResults,TrendingResults}.tsx` và README. Test quy tắc D1–D4 tại `backend/tests/test_document_detail.py`; test web tại `web/src/lib/api/documents.test.ts` và `web/src/components/{DocumentDetailView,DocumentResults,TrendingResults}.test.tsx`.

**Xong khi:** một paper có repo và HN story liên kết hiện đủ cả 3 nguồn.

### 10. Đo và chốt MVP

- Sau ≥ 7 ngày chạy thật, đo: số dòng snapshot/ngày so với ước tính ~140k (spec mục 2), mức dùng quota GitHub, độ mới dữ liệu của mỗi nguồn (`max(last_seen_at)`).
- Kiểm tiêu chí giá trị: ≥ 30% item trong top 50 trending 7 ngày có ≥ 2 nguồn liên kết.
- Cập nhật các ngưỡng trong spec theo số đo.

**Xong khi:** mọi tiêu chí MVP ở spec mục 8 đều đạt, hoặc các ngưỡng đã được chỉnh và ghi lý do.
