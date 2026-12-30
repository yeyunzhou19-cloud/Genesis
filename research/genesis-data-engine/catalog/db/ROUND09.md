# 独立 CPU 数据仓库

Linux、Python 3.11+，导入需 PyArrow。仅接收可信且已关闭的独立 SQLite 文件。仓库目录由专用用户持有，权限 0700，使用支持硬链接、原子替换和 flock 的本地文件系统。备份放到独立挂载的另一块盘。仅哈希校验，不能抵御有写权限者同时改动指针，敏感内容应使用加密磁盘。

在 catalog/db 中以 genesis 用户运行。第七轮私有库或此前第八轮输出均可作为起点，不要使用测试库。上一轮三个固定分片按 ROUND08.md 放入 raw。这里不执行联网抓取。

```sh
store=/srv/genesis/store
backup=/mnt/genesis-backup/store
mountpoint -q /mnt/genesis-backup || exit 1
python vault09.py "$store" init /srv/genesis/genesis07.sqlite
python vault09.py "$store" status
python vault09.py "$store" backup "$backup"
python vault09.py "$store" tick /srv/genesis/raw --limit 500
python vault09.py "$store" backup "$backup"
```

每批重新校验三份分片，扫描已处理组并跳过。无新增不换版本。CURRENT 指向校验后的只读完整快照。记录 status 输出中的版本号。每个版本都占完整空间，未自动清理，定期检查主盘和备份容量。指针切换后若备份失败，需要检查备份盘并重试 backup。单次导入异常则不执行该次服务的备份步骤。

原仓库回退用 python vault09.py "$store" activate "$旧版本号"。从备份恢复到全新目录用 python vault09.py "$backup" backup /srv/genesis/recovered，随后检查 status、版本号和数量，确认后再切换服务路径。不要原地编辑快照。

定时模板默认未安装。核对专用用户、挂载点、代码路径及虚拟环境后，将两个单元安装到 /etc/systemd/system，执行 systemctl daemon-reload，再用 systemctl enable --now genesis-data.timer 启用。北京时间每天 03:15，停机错过后补跑。通过 journalctl -u genesis-data.service 检查日志。缺少独立备份挂载会跳过任务。

本地演练用第七轮 720 条候选和 456 条受保护记录，在同一临时磁盘完成初始化、复制和恢复，cmp 一致。不是异地容灾验证。合成分片验证重复执行和回退。没有部署常驻服务，也没有开放训练。
