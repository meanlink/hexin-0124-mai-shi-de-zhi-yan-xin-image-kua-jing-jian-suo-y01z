# 脉石 · 地质岩芯图像跨井检索

白谷地勘的岩芯小组要为匿名参考井找横向旁证。编录员输入一段连续取芯区，其他孔的照片必须经过各自比例校准及深度复测。交给地质编辑的是各孔自己的深度和版本。

## 启动

```sh
python3 -m app demo
python3 -m unittest -q
docker compose up --build --wait
```

API 默认监听 `127.0.0.1:19833`。本地 CLI 操作通过 `python3 -m app commands --role operator` 查看。
服务端使用 Python 3.11.2 标准库。SQLite 持久化、HTTP 调用、权限及备份流程见 [运行文档](docs/operating.md)。
演示账号及登录方式见 [角色说明](docs/roles.md)。

## 业务记录

- **钻孔测深基准**。孔自己的测深零点必须保留。在孔号对不上时隔离整孔数据。。写入 `register-bore`，查询 `list-bore`，操作 `bore-datum`, `isolate-bore`。
- **取芯照片段**。取芯率和原孔天然边界参与照片段注册。。写入 `ingest-core`，查询 `list-core`，操作 `core-continuity`。
- **照片比例校尺**。像素定位通过偏移及残差计算一个可核对的区间。。写入 `measure-tile`，查询 `list-survey`，操作 `pixel-from-depth`, `void-survey`。
- **跨井旁证条件**。只比较不同孔且岩性相同的区间，以重叠百分比和复测残差排序。。写入 `open-rock-query`，查询 `list-brief`，操作 `compare-rock-windows`。
- **交付旁证票**。旁证交付保留孔号、原坐标系和复测版次，查询时重验约束。。写入 `file-rock-reference`，查询 `list-reference`，操作 `print-rock-reference`。

## CLI 示例

```sh
python3 -m app seed
python3 -m app call compare-rock-windows --role viewer --body '{"record_id": "J-7"}'
python3 -m app call print-rock-reference --role viewer --body '{"record_id": "E-41"}'
python3 -m app call isolate-bore --role admin --body '{"record_id": "BH-X2", "expected": 1}'
python3 -m app call print-rock-reference --role viewer --body '{"record_id": "E-41"}'
```

示例记录和验证命令在 `fixtures/`、`tests/`。授权边界和动作返回的记录版次均可从 HTTP 响应核查。
