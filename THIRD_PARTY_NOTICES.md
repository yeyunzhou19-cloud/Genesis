# 第三方边界

Genesis 根 LICENSE 为 MIT，仅适用于有权按该许可分发的部分。H1 独立实现，未复制或改写清单中的上游文件，未引入第三方权重、NOTICE 或新运行依赖。参考映射见 [固定源码矩阵](docs/research/open-source-reuse-matrix.md)，字节摘要见 experiments/h0/sources.sha256。引用不等于获得授权。

- 既有 experiments/s1/upstream/ 对应 SakanaAI/continuous-thought-machines 的 4a6c9c3，保留 upstream/LICENSE 和源文件声明，变动见 s1/README.md。tools/prepare_ctm.py 下载的是另一个项目 continuous-memory-machines 的 2bdb6a4，存于未跟踪的 runs/upstream。该提交未核得根许可，不能套用前者许可。H1 不依赖这些单元，后续商用或再分发前单独解决。
- 仅作参考的 MIT 项目通常可商用，分发须保留版权及许可。BSD-3-Clause 另禁止借名背书。Apache-2.0 需保留许可与适用声明、标注修改、处理适用 NOTICE，并注意专利终止条款与商标限制。Megatron-LM、GPT-NeoX、autoresearch 等未获逐文件放行。任何后续移植须按实际提交附版权、许可、适用 NOTICE 与修改映射。
- requirements.lock 为既有环境。PyTorch 为 BSD 风格并含第三方组件，NumPy 为 BSD 风格并含独立数学库条款；仅本机安装，不随本分支分发。各 wheel 的许可文件与元数据单独列在 experiments/h0/licenses.tsv，不能替代二进制分发审查。
- 语料来自 Project Gutenberg。23818 鏡花緣文件首尾有地域与再分发说明，见 https://www.gutenberg.org/ebooks/23818 和 https://www.gutenberg.org/policy/license.html 。仅本地实验，按使用地区复核，未上传正文或授予商业训练许可。历史权重仅用于原仓库复核，模型卡、数据权利与上游代码许可分开核实，未在本轮重新发布。H1 随机初始化，无下载预训练权重。
