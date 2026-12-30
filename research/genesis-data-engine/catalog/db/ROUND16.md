# 第十六轮 · 隔离重放与问答错配筛查

私有包的 priority16.csv 是 600 条试审记录的分流结果，0 优先。保留此前全部 110 条优先项，新增 11 条匹配提醒和 4 条代码待查。两人先各自独立审核，再查信号，避免相互影响。样本正文与空白评审表仍取自第十四轮。不能凭此放行训练。报告中 330 条 unchanged 仅继承上轮信号。

## 代码

Python 3.12 主机，wasmtime 51.0.0。运行时下载地址与固定 SHA-256 在 wasi16.py。使用预先核验摘要的 CPython 3.15.3 WASI 发行包，临时只读映射其中的 lib，不传主机环境、用户数据目录或网络套接字。不将外部代码交给宿主 Python 执行。每个附带测试单独创建 WASI 实例。限制 128 MiB 线性内存、20 亿燃料单位、4 秒中断计时、输出采集 8 KiB。限制不涵盖宿主编译器资源。启动自检包括读写限制、网络、内存、循环及失败断言。只适配固定试审包，不是任意不可信代码的安全服务。

final.jsonl 每个字符对应原测试顺序。P 为包含 assert 语法且正常返回，未证明执行到了断言。N 无 assert，M 缺文件，T 运行时中断，F 断言失败，E 其他异常，? 无完整回执。测试与解答在同一个客体解释器内，不防伪造，原测试也可能有误。116 条所有测试为 P，不表示独立证明答案正确。

14188、20706 有三项仅调用未断言。14865 缺测试 CSV，5015 原测试发生中断，额外只导入 unittest.mock 即可复现燃料耗尽。retry.json 将该条燃料上限增加至 60 亿后仍中断。supp.json 中四条独立补测均正常返回，检查输出、状态或模拟文件内容，覆盖有限，不覆盖原结果。

## 错配模型

原先受阻的推理组件未运行。使用 scikit-learn 1.8.0、NumPy 2.3.5、SciPy 1.17.0 做纯本地的二分类诊断。对每个来源随机分五折，每折 10 条。每轮保留一折检验，两模型分别取其余两折与另外两折，训练样本互不重叠。只输入统计特征。逻辑回归使用词面覆盖，极端随机树使用数字、词项、连续片段和长度。原配对作弱正例，同来源循环错配作负例。未保存分类器参数，也未更新 Genesis 权重。

人工错配对照中 140/150 被两者共同标记，8 条分歧，2 条均漏报。原配对中 25 条共同提醒，13 条分歧。不能推断真实正确率，原配对可能错误，顺移也可能恰好合理。模型特征相关，不能取代两个独立语义评审，尤其不适合事实核验、翻译及短答案。

## 复现

把第十四轮 pilot14.jsonl 放在当前目录。准备新目录 work，复制包内 priority15.csv 到其中，准备上述固定版本的运行时压缩包 python.zip。请在可信 Linux 工作机执行，先确保依赖和只读目录配置符合要求。勿在公共电脑上解压样本。

```sh
python wasi16.py python.zip pilot14.jsonl work/final.jsonl
python supplemental16.py python.zip pilot14.jsonl > work/supp.json
python retry16.py python.zip pilot14.jsonl > work/retry.json
python match16.py pilot14.jsonl work/matches.json > work/stats.json
python combine16.py work pilot14.jsonl
```

仅核对汇总时，在空目录复制 final.jsonl、priority15.csv、stats.json、matches.json 作为 work 的输入即可。独立保留原始和补测结果。不要公开行级文件。
