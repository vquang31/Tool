# Run PowerShell
npx -y @agentmemory/agentmemory@latest

# AgentMemory: Skills và MCP Tools

Tài liệu này tổng hợp từ AgentMemory `0.9.29` (`rohitg00/agentmemory`). Phiên bản này cung cấp **17 skills** và **54 MCP tools**.

## 1. Phân biệt Skill và Tool

```text
Yêu cầu của người dùng
        |
        v
Skill: hướng dẫn agent nên làm gì, kiểm tra gì và gọi tool nào
        |
        v
Tool: API thực thi thao tác thật trên AgentMemory
        |
        v
REST/iii-engine -> state store, search index, graph và session data
```

- **Skill** là playbook bằng Markdown. Nó dạy agent quy trình, điều kiện sử dụng, kiểm tra an toàn và cách trình bày kết quả. Skill không trực tiếp lưu hay xóa dữ liệu.
- **Tool** là hàm MCP thực thi thao tác thật, ví dụ lưu memory, tìm kiếm, tạo action hoặc xóa dữ liệu. Phần lớn tool gọi REST API của AgentMemory ở phía sau.
- Khi dùng `AGENTMEMORY_TOOLS=core`, chỉ 8 tool cốt lõi được công bố. `all` là mặc định và công bố đủ 54 tool.

## 2. Skills

### 2.1. Skills người dùng có thể gọi trực tiếp

| Skill | Ví dụ gọi | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `remember` | `/remember Luôn dùng PostgreSQL cho analytics` | Lưu một quyết định, sự thật hoặc insight vào memory dài hạn. | Tách nội dung chính, tạo 2-5 concept cụ thể, lấy file liên quan rồi gọi `memory_save`. Nội dung gần trùng sẽ thay thế phiên bản cũ trong kết quả recall nhưng vẫn giữ version chain. |
| `recall` | `/recall AgentMemory local trên Windows` | Tìm lại quyết định, quan sát và kiến thức từ các session trước. | Gọi `memory_smart_search`, kết hợp BM25, vector embedding và graph; chỉ trình bày dữ liệu thật mà tool trả về. |
| `recap` | `/recap this week` hoặc `/recap last 10` | Tổng hợp nhiều session gần đây theo ngày. | Lấy session bằng `memory_sessions`, lọc theo project/thời gian, rồi recall các observation quan trọng để tạo bản tổng kết. |
| `handoff` | `/handoff` hoặc `/handoff D:\repo` | Tiếp tục công việc từ session gần nhất của đúng project. | Khớp session theo ranh giới thư mục, ưu tiên session hoàn thành gần nhất, recall các concept chính và đưa câu hỏi còn bỏ ngỏ lên trước. |
| `forget` | `/forget old api key` | Xóa các memory cụ thể vì sai, cũ hoặc nhạy cảm. | Tìm memory trước, hiển thị chính xác mục sẽ xóa, chờ xác nhận rõ ràng rồi mới gọi `memory_governance_delete`. Lesson được xóa riêng bằng `memory_lesson_delete`. |
| `lesson` | `/lesson Luôn chạy vitest với --run trong CI` | Lưu một quy tắc hành vi rút ra từ sửa lỗi hoặc góp ý. | Chuyển sự việc thành một quy tắc có trigger, hành động và hậu quả; lưu kèm confidence. Quy tắc trùng lặp được tăng confidence, quy tắc không dùng sẽ suy giảm theo thời gian. |
| `session-history` | `/session-history` | Hiển thị timeline các session gần đây của project. | Gọi `memory_sessions`, sắp xếp ngược thời gian và trình bày ID, trạng thái, số observation cùng highlight của từng session. |
| `commit-context` | `/commit-context src/auth.ts:42` | Giải thích commit nào tạo ra một dòng/file và session agent liên quan. | Dùng `git blame` hoặc `git log` để lấy SHA thật, sau đó gọi `memory_commit_lookup` để nối commit với session và observation. |
| `commit-history` | `/commit-history branch=main limit=20` | Liệt kê các commit đã được liên kết với session agent. | Gọi `memory_commits`, lọc branch/repo, rồi trình bày commit và session theo thứ tự mới nhất trước. |

### 2.2. Skills tham chiếu nội bộ

Các skill này thường được agent tự nạp khi cần; chúng không phải slash command dành cho người dùng.

| Skill | Ví dụ tình huống | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory-discipline` | Bắt đầu một task phức tạp | Quy định thói quen recall trước khi làm, save khi quyết định đã chốt và lesson khi bị sửa. | Dùng search ở đầu task; chỉ lưu quyết định khó suy ra từ code; để hooks đảm nhiệm nhật ký thao tác thông thường. |
| `agentmemory-mcp-tools` | Cần chọn đúng tool hoặc đúng tham số | Danh mục chính thức của 54 MCP tools. | Đọc registry sinh tự động từ source, phân tool theo nhóm và yêu cầu agent chỉ truyền các field được tài liệu hóa. |
| `agentmemory-rest-api` | Host không hỗ trợ MCP hoặc cần tích hợp HTTP | Hướng dẫn gọi REST API của AgentMemory. | Ánh xạ thao tác memory sang endpoint dưới `/agentmemory/*`, dùng JSON và Bearer token khi có `AGENTMEMORY_SECRET`. MCP thực chất là bridge trên REST. |
| `agentmemory-config` | Cấu hình model, port, auth hoặc feature flag | Hướng dẫn `.env`, provider, tool visibility và cụm port. | AgentMemory đọc `KEY=value` từ môi trường và `~/.agentmemory/.env`; restart server để áp dụng. |
| `agentmemory-agents` | Kết nối AgentMemory với Codex, Antigravity, Cursor... | Hướng dẫn `agentmemory connect <agent>` và đường dẫn config của từng host. | Adapter merge MCP server vào config hiện có, giữ nguyên server khác; host dùng MCP stdio bridge để gọi REST server. |
| `agentmemory-hooks` | Debug vì session không tự được ghi lại | Giải thích hook tự động capture prompt, tool use, session và commit. | Lifecycle hooks biến hoạt động agent thành observation. LLM compression và context injection là các bước tùy chọn, tách khỏi capture. |
| `agentmemory-architecture` | Cần hiểu data flow, storage hoặc iii-engine | Mô tả kiến trúc tổng thể của hệ thống. | iii-engine định tuyến function/trigger; observation được capture, index bằng BM25/vector/graph, lưu theo session và phục vụ lại qua REST/MCP. |
| `write-agentmemory-skill` | Viết hoặc review một skill mới | Quy chuẩn cấu trúc skill của AgentMemory. | Yêu cầu `SKILL.md` ngắn, có frontmatter, quick start, workflow, anti-pattern và checklist; bảng dữ liệu phải sinh từ source để tránh drift. |

## 3. MCP Tools

Dấu **Core** nghĩa là tool có mặt khi chạy `AGENTMEMORY_TOOLS=core`. Các tool còn lại cần `AGENTMEMORY_TOOLS=all`, cũng là mặc định.

### 3.1. Lưu, tìm kiếm và truy xuất

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_save` | Có | Lưu insight, quyết định, pattern hoặc fact vào memory dài hạn. | Ghi nội dung kèm type, concepts, files, project và agent ID; index hóa để các lần recall sau tìm được. |
| `memory_recall` | Có | Tìm observation từ các session trước bằng truy vấn tập trung. | Xếp hạng kết quả liên quan theo search index, confidence/importance và giới hạn token/format mà caller yêu cầu. |
| `memory_smart_search` | Có | Tìm kiếm mở bằng keyword, semantic và graph. | Hợp nhất BM25, vector similarity và graph expansion; trả bản tóm tắt trước rồi cho phép mở rộng các observation ID cần thiết. |
| `memory_file_history` | Không | Tìm các observation trước đây liên quan tới một hoặc nhiều file. | Lọc index theo đường dẫn file và có thể loại session hiện tại để chỉ lấy lịch sử cũ. |
| `memory_timeline` | Không | Hiển thị observation trước và sau một mốc thời gian/từ khóa. | Chọn một anchor, sau đó đọc một cửa sổ observation theo trình tự thời gian ở hai phía. |
| `memory_profile` | Không | Tạo profile của user/project với concept và file pattern nổi bật. | Tổng hợp tần suất concept, file và hành vi đã ghi; có thể ép rebuild bằng `refresh`. |
| `memory_patterns` | Không | Phát hiện pattern lặp lại qua nhiều session. | Nhóm các observation tương tự theo project rồi tìm chủ đề hoặc hành vi xuất hiện nhiều lần. |
| `memory_vision_search` | Không | Tìm screenshot bằng mô tả văn bản hoặc hình tương tự. | Dùng CLIP embedding để so sánh ảnh với text/ảnh query; cần bật `AGENTMEMORY_IMAGE_EMBEDDINGS=true`. |

### 3.2. Session, commit và xuất dữ liệu

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_sessions` | Có | Liệt kê session gần đây, trạng thái và số observation. | Đọc metadata session trong state store và trả danh sách theo thời gian. |
| `memory_commits` | Không | Liệt kê commit đã liên kết với session agent. | Đọc commit metadata được post-commit hook ghi lại; hỗ trợ lọc branch, repo và giới hạn số lượng. |
| `memory_commit_lookup` | Không | Tìm session đã tạo ra một SHA cụ thể. | Tra bảng liên kết commit-session rồi trả metadata commit và các session liên quan. |
| `memory_export` | Không | Xuất toàn bộ dữ liệu memory thành JSON. | Tuần tự hóa state được lưu để backup, migrate hoặc phân tích bên ngoài. |
| `memory_obsidian_export` | Không | Xuất memories, lessons, crystals và sessions sang Obsidian. | Chuyển record thành Markdown có YAML frontmatter và wikilinks để xem trong graph của Obsidian. |
| `memory_snapshot_create` | Không | Tạo snapshot có version bằng Git cho state hiện tại. | Chụp trạng thái memory và commit snapshot với message để có lịch sử phục hồi/đối chiếu. |
| `memory_compress_file` | Không | Rút gọn file Markdown để tiết kiệm token. | Giữ heading, URL và code block, nén phần văn xuôi, đồng thời tạo file `.original.md` làm bản sao trước khi ghi. |
| `memory_claude_bridge_sync` | Không | Đồng bộ với file `MEMORY.md` native của Claude Code. | Đọc để import hoặc ghi để export state giữa hai hệ memory theo hướng được chọn. |

### 3.3. Lessons, consolidation và tri thức cấp cao

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_lesson_save` | Có | Lưu quy tắc hành vi kèm confidence. | Chuẩn hóa lesson theo content/context/project; nội dung trùng sẽ củng cố record cũ thay vì tạo bản sao. |
| `memory_lesson_recall` | Không | Tìm lesson phù hợp trước khi ra quyết định. | Search lesson index rồi xếp theo confidence và độ mới. |
| `memory_lesson_delete` | Không | Loại một lesson khỏi kết quả recall. | Soft-delete theo lesson ID; lần save cùng nội dung sau đó sẽ tạo lesson mới. |
| `memory_consolidate` | Có | Chạy pipeline working -> episodic -> semantic -> procedural. | Gom memory chi tiết thành kiến thức ngày càng cô đọng và bền vững ở từng tầng. |
| `memory_reflect` | Có | Suy ngẫm qua nhiều memory để tạo insight cấp cao. | Duyệt knowledge graph, nhóm concept liên quan rồi dùng LLM tổng hợp insight mới hoặc củng cố insight cũ. |
| `memory_insight_list` | Không | Liệt kê các insight đã tổng hợp. | Lọc insight theo project, confidence tối thiểu và giới hạn số lượng. |
| `memory_crystallize` | Không | Nén chuỗi action hoàn thành thành crystal digest. | Dùng LLM rút ra narrative, kết quả, file bị ảnh hưởng và bài học từ nhiều action liên quan. |

### 3.4. Knowledge graph, quan hệ và facet

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_graph_query` | Không | Tìm entity và quan hệ trong knowledge graph. | Search node theo tên/type hoặc BFS từ một node bắt đầu tới độ sâu tối đa. |
| `memory_relations` | Không | Tìm các memory có quan hệ với một memory cụ thể. | Duyệt graph từ memory ID theo số hop và confidence tối thiểu. |
| `memory_facet_tag` | Không | Gắn tag có cấu trúc `dimension:value`. | Lưu facet lên action, memory hoặc observation để phân loại đa chiều. |
| `memory_facet_query` | Không | Truy vấn theo nhiều facet với logic AND/OR. | Khớp toàn bộ `matchAll`, bất kỳ `matchAny`, rồi lọc theo loại target. |

### 3.5. Action, dependency và điều phối công việc

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_action_create` | Không | Tạo work item có priority, parent và dependency. | Lưu action thành node có quan hệ `requires`/parent để AgentMemory tính trạng thái có thể làm. |
| `memory_action_update` | Không | Cập nhật trạng thái, priority hoặc kết quả action. | Ghi transition của action; trạng thái `done` có thể mở khóa các action phụ thuộc. |
| `memory_frontier` | Không | Liệt kê mọi action hiện không bị chặn. | Loại action có dependency chưa hoàn tất hoặc lease xung đột, rồi xếp theo priority và urgency. |
| `memory_next` | Không | Chọn một action quan trọng nhất tiếp theo. | Chấm điểm dependency, priority và độ mới rồi trả ứng viên đứng đầu. |
| `memory_lease` | Không | Khóa độc quyền một action cho một agent. | Acquire/renew lease có TTL để tránh hai agent làm trùng; release có thể kèm kết quả và hoàn tất action. |
| `memory_checkpoint` | Không | Tạo hoặc resolve cổng kiểm tra bên ngoài. | Gắn CI, approval, deploy hoặc external status vào action; chỉ mở khóa khi checkpoint passed. |
| `memory_sentinel_create` | Không | Tạo watcher theo event như timer, webhook hoặc threshold. | Lưu điều kiện và danh sách action bị gate; khi điều kiện xảy ra sentinel tự mở khóa chúng. |
| `memory_sentinel_trigger` | Không | Kích hoạt một sentinel từ bên ngoài. | Đánh dấu sentinel đã fire, lưu result payload và giải phóng action liên kết. |
| `memory_sketch_create` | Không | Tạo action graph tạm thời để thử một hướng làm việc. | Lưu graph ephemeral có TTL, cho phép khám phá mà chưa đưa vào backlog chính thức. |
| `memory_sketch_promote` | Không | Chuyển sketch thành action chính thức. | Sao chép/promote graph tạm sang action store bền vững và giữ dependency. |
| `memory_routine_run` | Không | Khởi tạo một workflow mẫu đã đóng băng. | Đọc routine template và tạo chuỗi action cùng dependency định sẵn. |

### 3.6. Memory slots có cấu trúc

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_slot_create` | Không | Tạo vùng nhớ có tên và giới hạn kích thước. | Lưu một slot ở scope project/global, tùy chọn pinned để inject vào context. |
| `memory_slot_list` | Không | Liệt kê tất cả slot có thể truy cập. | Hợp nhất pinned, project và global slots rồi trả metadata. |
| `memory_slot_get` | Không | Đọc nội dung một slot theo label. | Resolve label trong scope hiện tại và trả nguyên nội dung. |
| `memory_slot_append` | Không | Nối thêm text vào slot. | Append khi chưa vượt `sizeLimit`; nếu quá giới hạn trả lỗi để agent compact trước. |
| `memory_slot_replace` | Không | Thay toàn bộ nội dung slot. | Ghi đè có kiểm tra `sizeLimit`, thường dùng sau khi cô đọng nội dung cũ. |
| `memory_slot_delete` | Không | Xóa một slot. | Loại slot theo label, kể cả slot mặc định nếu không được đánh dấu read-only. |

### 3.7. Team, mesh và tín hiệu giữa agents

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_mesh_sync` | Không | Đồng bộ memories/actions với AgentMemory peer. | Push, pull hoặc đồng bộ hai chiều với một peer hay toàn bộ peer đã cấu hình. |
| `memory_team_feed` | Không | Xem các item được chia sẻ gần đây trong team. | Đọc shared feed và giới hạn số item mới nhất. |
| `memory_team_share` | Không | Chia sẻ một memory, observation hoặc pattern cho team. | Đưa item ID vào shared channel nhưng vẫn giữ provenance của người gửi. |
| `memory_signal_send` | Không | Gửi message cho agent khác hoặc broadcast. | Ghi signal có sender, recipient, type, thread/reply và TTL. |
| `memory_signal_read` | Không | Đọc signal dành cho một agent. | Lọc theo agent/thread/trạng thái unread và đánh dấu message đã giao là read. |

### 3.8. Kiểm tra, provenance và quản trị dữ liệu

| Tool | Core | Tác dụng | Nguyên lý hoạt động |
| --- | --- | --- | --- |
| `memory_diagnose` | Có | Kiểm tra sức khỏe của các subsystem. | Quét actions, leases, sentinels, sketches, signals, sessions, memories và mesh để tìm state kẹt hoặc mồ côi. |
| `memory_heal` | Không | Tự sửa lỗi có thể sửa được. | Chạy các repair rule như expire lease cũ, dọn orphan và mở khóa action; hỗ trợ dry-run trước. |
| `memory_audit` | Không | Xem lịch sử thao tác trên memory. | Đọc audit log, có thể lọc theo loại operation và giới hạn số entry. |
| `memory_verify` | Không | Xác minh nguồn gốc của memory/observation. | Lần theo citation chain về observation và session gốc, trả provenance cùng confidence. |
| `memory_governance_delete` | Không | Xóa memory cụ thể với dấu vết audit. | Xóa theo danh sách memory ID và ghi lý do để thao tác quản trị vẫn truy vết được. |

## 4. Luồng sử dụng đề xuất

### Công việc thông thường

1. Đầu task: `memory_smart_search` hoặc `/recall`.
2. Khi chốt một quyết định khó suy ra từ code: `memory_save` hoặc `/remember`.
3. Khi người dùng sửa một quy tắc làm việc: `memory_lesson_save` hoặc `/lesson`.
4. Hooks tự ghi prompt, tool use và session; không cần save lại nhật ký thao tác.
5. Cuối chu kỳ: `memory_consolidate`; định kỳ dùng `memory_reflect` nếu đã cấu hình LLM.

### Khi dùng nhiều agents

1. Dùng chung một AgentMemory instance nếu muốn Codex, Antigravity và agent khác chia sẻ kiến thức.
2. Gắn `agentId` để biết record đến từ agent nào.
3. Dùng action + dependency + lease để tránh làm trùng.
4. Dùng signals/team feed khi agents cần trao đổi bất đồng bộ.
5. Chỉ dùng nhiều instance khi cần tách dữ liệu; dùng `memory_mesh_sync` nếu sau đó muốn chia sẻ có kiểm soát.

## 5. Các lưu ý quan trọng

- `memory_governance_delete`, `memory_lesson_delete` và `memory_slot_delete` là thao tác xóa; cần xác định đúng ID/label và xác nhận trước.
- `memory_compress_file` thay đổi file nhưng tạo `.original.md` trước.
- `memory_heal` có thể thay đổi state; nên chạy `dryRun=true` trước.
- Search và capture cơ bản không cần API key. LLM chỉ bổ sung compression, consolidation, reflection và graph extraction chất lượng cao hơn.
- `memory_vision_search` chỉ hoạt động khi bật image embeddings.
- Commit tools chỉ có dữ liệu khi hook/post-commit đã liên kết commit với session.
- Skills và tools có thể thay đổi theo phiên bản; nên regenerate tài liệu khi nâng cấp package.
