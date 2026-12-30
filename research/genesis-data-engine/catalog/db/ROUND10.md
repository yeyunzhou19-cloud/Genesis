# CPU 主机上线检查

沿用 ROUND09.md 的初始化流程。先确认独立备份盘已经挂载并完成初次备份。以 genesis 身份在 catalog/db 下使用 /opt/genesis/venv/bin/python preflight10.py。返回 ready=true 后再安装更新后的服务并启用定时器。首次使用 systemctl start genesis-data.service 后查看日志和主备 status 中的版本号。

本版将挂载条件改为断言。缺少挂载时启动会失败，挂载依赖也可能先失败。检查私有目录、当前快照、三个分片是否存在、Python 导入和磁盘空间。主盘预留大于当前快照三倍、备份盘大于两倍，仅是经验下限。不同文件系统不保证物理隔离，仍应核对存储设备。实际导入另行验证文件摘要。

仅在临时环境验证两个失败路径，使用本机解释器替换路径的单元副本通过 systemd-analyze verify。未在目标主机启动服务。检查不会联网下载分片、创建目录或租用资源。
