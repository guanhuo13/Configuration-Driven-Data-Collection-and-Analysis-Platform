# 基于curl(bash)命令采集json数据

## 1. 目标
基于 curl(bash) 请求描述，采集深交所公告接口中的 json 数据（重点是 data 字段），并落地为 CSV 文件。

## 2. 本次实测执行结果（已成功）
- 执行方式：调用后端工作流接口 workflow/dry-run 完整执行 collection 节点
- run_id：run_20260330052029_513c10
- 执行状态：success
- 产出 CSV：backend/runs/collection/szse_notice_20260330_132029.csv
- CSV 行数：51 行（1 行表头 + 50 行数据）
- 原始响应落盘：backend/runs/collection/szse_notice_raw.jsonl

## 3. 本次使用的关键思路
1. 直接使用 curl 命令作为 call.input_mode = curl 的输入。
2. 通过 extract.rules 中的 json_path = $.data 提取公告列表。
3. 增加 record_count 和 company_count 字段，便于核对分页总量。
4. storage 指向 runs/collection 并指定 csv_file_name，保证落盘可追踪。

## 4. 最小可复用配置结构
说明：下面是核心字段结构，按项目工作流规范放入 collection 节点 parameters 即可。

- call
  - input_mode: curl
  - curl_command: 你的 curl(bash) 原文
  - timeout_seconds: 30
- extract
  - mode: api
  - parser: json_path
  - rules:
    - field: records, json_path: $.data
    - field: record_count, json_path: $.recordCount
    - field: company_count, json_path: $.companyCount
- storage
  - storage_path: runs/collection
  - csv_file_name: 自定义文件名
  - raw_dump_enabled: true

## 5. 成功经验总结
1. 先验证接口是否真实返回 data，再写提取规则，能显著减少联调失败次数。
2. 使用 curl 解析接口可快速复刻浏览器请求头，降低反爬导致的空数据概率。
3. 采集结果建议同时保留 CSV 和 raw.jsonl：
   - CSV 便于分析与二次处理
   - raw.jsonl 便于追溯和排错
4. 每次执行使用带时间戳的 csv_file_name，可避免覆盖历史产物。

## 6. 注意事项（非常重要）
1. 路径相对性：
   - collection 的 storage_path 是相对后端启动目录解析的。
   - 若后端在 backend 目录启动，runs/collection 会落到 backend/runs/collection。
2. PowerShell 与 curl 头部差异：
   - 在 PowerShell 里直接请求接口时，Connection: keep-alive 可能触发参数冲突。
   - 建议调试时先用最小必要请求头，执行稳定后再补充。
3. sec-ch-ua 这类带引号头部在命令行转义复杂：
   - 在 shell 中容易因引号转义失败导致命令报错。
   - 平台内建议优先走 parse-curl 或直接粘贴完整 curl 文本给系统解析。
4. 当前提取器是通用 JSON Path 读取：
   - $.data 能拿到整条公告对象。
   - 若要直接拆平 announList 子数组为多列，通常需要额外的后处理步骤。

## 7. 快速自检清单
1. health 接口是否正常。
2. dry-run 返回是否 accepted=true 且 status=success。
3. CSV 文件是否存在且行数大于 1。
4. 第一行数据中 records 字段是否含 secCode、secName、announList。

## 8. 本次产物路径
- CSV：backend/runs/collection/szse_notice_20260330_132029.csv
- 原始响应：backend/runs/collection/szse_notice_raw.jsonl
