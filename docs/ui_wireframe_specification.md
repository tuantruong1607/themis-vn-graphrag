# Themis VietLegal GraphRAG — UI/UX Wireframe & System Architecture Specification

> **Aesthetic Family:** Linear-style Dark Precision · Obsidian Zinc (`#09090b`) & Legal Emerald (`#10b981`) · Geist Sans + Geist Mono · Responsive CSS Grid & Tactile Micro-Interactions.

---

## 1. Kiến trúc Tổng thể Hệ thống Giao diện (Frontend Sitemap)

```mermaid
graph TD
    A[Themis Application] --> B[1. Public Landing Page /]
    A --> C[2. User Research Workbench /workbench]
    A --> D[3. Admin & Graph Ops Dashboard /admin]

    B --> B1[Hero Interactive Sandbox]
    B --> B2[GraphRAG vs Vector Architecture Matrix]
    B --> B3[Golden Set Benchmark Live Metrics]
    B --> B4[Compliance & Safe Rejection Policy]

    C --> C1[Multi-Stage Query Input & Prompt Library]
    C --> C2[Grounded Answer Canvas with Citation Chips]
    C --> C3[Slide-over Evidence & 1-Hop Graph Drawer]
    C --> C4[Technical Execution Trace & Latency Breakdown]

    D --> D1[Neo4j AuraDB Real-Time Node/Rel Metrics]
    D --> D2[Entity Resolution & Alias Merge Workbench]
    D --> D3[1-Click Golden Benchmark Regression Runner]
    D --> D4[Ingestion Manifest & Extraction Cache Manager]
```

---

## 2. Wireframe 1: Public Landing & Hero Page Window (`/`)

### 🖥️ Bố cục Wireframe:
```text
+----------------------------------------------------------------------------------------------------+
| [Logo] THEMIS · VietLegal GraphRAG       [Docs]  [Benchmark]  [GitHub]  [🟢 Neo4j Online: 473 Chunks] [Vào Workbench ->] |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|                                         [ ✨ ANTI-HALLUCINATION LEGAL KNOWLEDGE GRAPH ]             |
|                  Tra cứu & Hỏi đáp Pháp luật Căn cứ Bằng chứng                                    |
|         Hệ thống GraphRAG kết hợp đồ thị tri thức Neo4j và vector 1536 dims, bảo chứng toàn vẹn    |
|                                    qua mã định danh SHA-256.                                       |
|                                                                                                    |
|   +--------------------------------- HERO INTERACTIVE WINDOW -----------------------------------+  |
|   | Mode: [🔘 Graph + Vector] [⚪ Vector Only]     Top-K: [5 ▾]     Threshold: [0.82]             |  |
|   | ------------------------------------------------------------------------------------------- |  |
|   |  > S_ự khác biệt cơ bản giữa Quy chuẩn kỹ thuật môi trường và Tiêu chuẩn môi trường là gì?  |  |
|   |                                                                                [ Tra cứu ↵ ] |  |
|   | ------------------------------------------------------------------------------------------- |  |
|   |  [✓ Chuẩn hóa ngữ cảnh] -> [✓ Phân loại Multi-hop] -> [✓ Neo4j 1-hop] -> [✓ Đối soát trích dẫn]|  |
|   |                                                                                             |  |
|   |  Quy chuẩn kỹ thuật môi trường là quy định BẮT BUỘC áp dụng [#570aef1b] nhằm kiểm soát       |  |
|   |  ô nhiễm, trong khi Tiêu chuẩn môi trường mang tính TỰ NGUYỆN [#0ebba54e] để khuyến khích   |  |
|   |  bảo vệ môi trường.                                                                         |  |
|   |                                                                                             |  |
|   |  📎 Căn cứ: [📦 #570aef1b · Điều 3]  [📦 #0ebba54e · Điều 3]        ⚡ Latency: 406ms | 1-hop |  |
|   +---------------------------------------------------------------------------------------------+  |
|                                                                                                    |
|  +------------------------------ LIVE BENCHMARK METRICS (N=60) -------------------------------+   |
|  |    Hit@1: 82.5%    |    Hit@5: 95.0%    |    MRR: 0.8771    |    Multi-hop: 65.0%         |   |
|  +--------------------------------------------------------------------------------------------+   |
+----------------------------------------------------------------------------------------------------+
```

---

## 3. Wireframe 2: Giao diện User Research Workbench (`/workbench`)

### 🖥️ Bố cục Wireframe (Bố cục Bất đối xứng kèm Slide-over Drawer):
```text
+----------------------------------------------------------------------------------------------------+
| [THEMIS WORKBENCH]           Chat Session #01 · Luật Bảo vệ môi trường 2020          [⚙️ Cài đặt] |
+------------------------------------------------------------------+---------------------------------+
| WORKSPACE CHAT & REASONING CANVAS                                | EVIDENCE & GRAPH INSPECTOR      |
|                                                                  |                                 |
| [User]: Thẩm quyền cấp Giấy phép môi trường của Bộ TN&MT?        | [CĂN CỨ PHÁP LÝ]  [❌ Đóng]      |
|                                                                  |                                 |
| [Themis AI]:                                                     | Mã ID: sha256:570aef1b59...     |
| 🟢 Đã xác thực & Đối soát căn cứ (Latency: 382ms · 1-hop)        | [Copy Hash 📋] [Đã Index Neo4j] |
|                                                                  | ------------------------------- |
| Theo quy định tại Điều 41 Luật BVMT 2020, Bộ Tài nguyên          | NỘI DUNG VĂN BẢN TRÍCH ĐOẠN:    |
| và Môi trường có thẩm quyền cấp giấy phép môi trường             | "1. Bộ Tài nguyên và Môi trường |
| đối với các đối tượng sau [#570aef1b]:                           | cấp giấy phép môi trường đối với|
| 1. Dự án đầu tư nhóm I đã được phê duyệt ĐTM.                    | các đối tượng quy định tại      |
| 2. Dự án đầu tư nhóm II thuộc thẩm quyền phê duyệt.              | Điều 39 của Luật này..."        |
|                                                                  | ------------------------------- |
| *Lưu ý: Hệ thống nghiên cứu thử nghiệm, không thay thế luật sư.* | THỰC THỂ PHÁP LÝ LIÊN QUAN (5): |
|                                                                  | [Bộ TN&MT] [Giấy phép MT]       |
| 📎 Căn cứ pháp lý trích dẫn:                                     | [Dự án đầu tư nhóm I] [ĐTM]     |
| [👉 #570aef1b - Điều 41 (Click để xem graph 1-hop)]              | ------------------------------- |
|                                                                  | QUAN HỆ ĐỒ THỊ 1-HOP TRÊN NEO4J:|
| [Trace kỹ thuật] ▾                                               | 🔹 [:PERMITS] -> Cấp phép MT    |
| • Router: Factoid Retrieval                                      | 🔹 [:REQUIRES] -> Phê duyệt ĐTM |
| • Chunks graded: 3/5 relevant · Filtered: 2 items                | 🔹 [:EXCEPTION_TO] -> Khoản 2   |
|                                                                  |                                 |
| ---------------------------------------------------------------- |                                 |
| [ Nhập câu hỏi tiếp theo... ("Ngoại lệ của điều này là gì?")   ] |                                 |
+------------------------------------------------------------------+---------------------------------+
```

---

## 4. Wireframe 3: Giao diện Admin & Graph Ops Dashboard (`/admin`)

### 🖥️ Bố cục Wireframe:
```text
+----------------------------------------------------------------------------------------------------+
| [THEMIS ADMIN]  |  [📊 Topology]  [🧬 Entity Deduplication]  [🧪 Benchmark Runner]  [💾 Cache Manager] |
+----------------------------------------------------------------------------------------------------+
| 1. NEO4J AURADB CLUSTER HEALTH (Live: neo4j+s://10feb0fd.databases.neo4j.io)                       |
| +-------------------+--------------------+--------------------+--------------------+---------------+ |
| | Chunk Nodes       | LegalEntity Nodes  | MENTIONS Edges     | Graph Logic Edges  | Vector Index  | |
| | 473 (100% Embed)  | 1,559 (Clean)      | 2,723              | 1,826              | ONLINE (100%) | |
| +-------------------+--------------------+--------------------+--------------------+---------------+ |
|                                                                                                    |
| 2. ENTITY RESOLUTION & SYNONYM WORKBENCH (Hợp nhất Thực thể Đồng nghĩa)                             |
| [ Tìm thực thể alias... | Ví dụ: "Bộ TN&MT" ]                                                      |
|   ├── "Bộ TN&MT" (Degree: 8)  ════════════► MERGE VÀO ════════════► "Bộ Tài nguyên và Môi trường"  |
|   ├── "UBND cấp tỉnh" (Degree: 14) ════════► MERGE VÀO ════════════► "Ủy ban nhân dân cấp tỉnh"     |
|   └── [ ⚡ Chạy Auto-Resolve theo Levenshtein/Cosine ]   [ 💾 Áp dụng Cypher Merge ]               |
|                                                                                                    |
| 3. GOLDEN BENCHMARK REGRESSION RUNNER (60 Câu hỏi Golden Set)                                      |
|   [ ▶️ Run Full Benchmark (Top-K=5) ]    Trạng thái: ✅ Đã lưu baseline (evaluation/reports/)      |
|   • Answerable Hit@5: 95.0%   • Multi-hop All-Required@5: 65.0%   • MRR: 0.8771   • p95: 698ms     |
+----------------------------------------------------------------------------------------------------+
```
