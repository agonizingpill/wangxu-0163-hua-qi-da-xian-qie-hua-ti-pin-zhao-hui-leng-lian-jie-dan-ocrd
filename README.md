# 花期达 · 鲜切花替品召回与冷链截单

青禾花材行的配货员靠群聊问货，常遇到品种缺货、截车漏单和禁售滞后。把品种精确匹配、色系替代和用途近邻按倒数排名融合，过滤超时冷链与受限产地，仓口按最新运力和批次版本扣扎。

服务处理婚庆花艺整扎补货请求，交付跨花场可发运批号与实扣扎数。提供本机命令和 JSON HTTP 接口。示例数据是虚构的，业务时间取请求里的日期、序号或分钟值。

## 终端演示

使用 Python 3.11.2，仅需标准库。从工程根目录运行，直接执行 `python3 -m app demo` 即可重放 11 步请求。每行包含动作、输入与实际响应，遇到预期拒绝会继续。演示使用临时数据库，退出即释放。

```sh
python3 -m app demo
python3 -m unittest
# 已有 pytest 的开发环境也可以执行
pytest -q
```

在空的业务库写入第一条记录并查询变更，重复执行同一请求号不会二次提交。

```sh
python3 -m app offer '{"lot": "L1", "farm": "西坡", "cultivar": "雪山", "shade": "白", "styles": ["婚礼"], "bundles": 8, "expiry": 500}' --request-id start-1
python3 -m app records harvests --id 'L1' --history
python3 -m app changes --after 0
```

完整样例保存在 `examples/flow.json`。`python3 -m app --db data/sample.db seed` 在空库执行成功步骤，非空库会直接跳过。命令参数传 `-` 可读取标准输入。`--expected 0` 表示只允许新增，其他值须与当前版本一致。拒绝的命令输出错误 JSON 至标准错误并返回 2。

## HTTP 服务

```sh
python3 -m app serve --port 23502
# 或使用容器启动网关、业务服务和三个后台任务
docker compose up -d --build --wait
```

二选一启动。在另一终端演示首次调用，使用空库。

```sh
url=http://127.0.0.1:23502
curl -s "$url/health"
token=$(curl -s "$url/login" -H 'Content-Type: application/json' -d '{"role":"operator","password":"operator-demo"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s "$url/actions/offer" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d '{"lot": "L1", "farm": "西坡", "cultivar": "雪山", "shade": "白", "styles": ["婚礼"], "bundles": 8, "expiry": 500}'
```

|业务动作|命令与接口尾段|记录集合|主键|结果字段|
|---|---|---|---|---|
|整扎批次|`offer`|`harvests`|`lot`|原始字段|
|冷链装载窗|`loadplan`|`shuttles`|`van`|原始字段|
|目的地禁售|`restrict`|`embargoes`|`notice`|原始字段|
|替花融合召回|`source`|`bouquets`|`request_id`|lots、plans|
|出库截单|`dispatch`|`dispatches`|`ticket`|loaded|

具体字段和请求样例见 [接口说明](docs/commands.md)。viewer 可查当前记录、历史和变更。 operator 可以提交业务命令，admin 还可调用 `/seed`。本地演示密码依次是 `viewer-demo`、`operator-demo`、`admin-demo`。上线前修改 `SIGNING_KEY`、`VIEWER_PASSWORD`、`OPERATOR_PASSWORD` 和 `ADMIN_PASSWORD`，默认仅绑定回环地址。命令行假设操作者已具备本地数据库读写权限。

## 目录结构

```text
app.py  命令解析和进程入口
domain/  业务实体、规则和状态变化
  __init__.py  注册命令及记录集合
  harvests.py  整扎批次的字段约束、存储和查询
  offer_handler.py  整扎批次的命令校验与关联更新
  shuttles.py  冷链装载窗的字段约束、存储和查询
  loadplan_handler.py  冷链装载窗的命令校验与关联更新
  embargoes.py  目的地禁售的字段约束、存储和查询
  restrict_handler.py  目的地禁售的命令校验与关联更新
  bouquets.py  替花融合召回的字段约束、存储和查询
  source_handler.py  替花融合召回的命令校验与关联更新
  dispatches.py  出库截单的字段约束、存储和查询
  dispatch_handler.py  出库截单的命令校验与关联更新
runtime/  服务运行和持久化
  validation.py, codec.py  字段校验、JSON 编解码和异常
  commands.py, storage.py, ledger.sql  事务、请求去重、版本日志和 WAL
  changes.py  增量游标和字段差异
  effects.py  按提交标识追踪关联写入和后续修订
  server.py, routes.py, security.py  HTTP 网关、请求路由和角色授权
  maintenance.py  更新计数、核对快照、原子备份
  scenario.py  独立演示和空库载入
examples/  flow.json 按执行顺序记录输入、业务结果和异常
tests/  unittest 业务分支、并发、HTTP、命令行和一致性测试
docs/  字段手册和运行维护说明
Dockerfile, docker-compose.yml, .env.example  镜像、服务和端口配置
requirements.txt, pyproject.toml  运行版本与依赖声明
```

`SERVICE_DB` 默认为 `data/service.db`，Compose 使用持久卷。`HTTP_PORT` 覆盖宿主端口。用 `docker compose down` 停止服务并保留数据。备份、权限与恢复步骤见 [运维说明](docs/operations.md)。
