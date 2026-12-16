# 贡献指南

英文版见 [CONTRIBUTING.en.md](CONTRIBUTING.en.md)。

先说一句：谢谢你愿意花时间参与。

## 可以贡献什么

- **技能提示词改进** —— 让 `/armil` 的指令更聪明，增加新子命令，或打磨判断逻辑。
- **项目推荐规则** —— 为目标岗位、技术栈、难度校准或验收标准补充新模板。
- **示例** —— `examples/` 下的真实对话走查。好的示例要能把从 `init` 到项目推荐的完整流程走一遍。
- **文档** —— 修错别字、把表述讲清楚、改进 README。
- **翻译** —— 维护或补充多语言文档（目前是中文和英文双版）。

## 开始之前

1. **Fork** 仓库并克隆到本地。
2. **建分支**，名字写清楚要干什么：

   ```bash
   git checkout -b feat/your-feature
   ```

3. **改代码 / 文档**。一个 pull request 只做一件事。
4. **提交**，信息按下面「提交信息」一节的格式写。
5. **推送**并向 `main` 开 **Pull Request**。

## 提交信息

格式照 Conventional Commits：

```
<type>(<scope>): <说明>
```

`type` 只能用下面这些：

| type | 什么时候用 |
|---|---|
| `feat` | 新能力，用户能感知到 |
| `fix` | 修 bug |
| `docs` | 只改文档 |
| `refactor` | 改结构，行为没变 |
| `perf` | 只为变快 |
| `test` | 只改测试 |
| `build` | 打包、依赖、构建配置 |
| `ci` | CI 配置 |
| `style` | 空格、换行、引号这类，不动逻辑 |
| `chore` | 杂活，上面都不算 |
| `revert` | 回滚某次提交 |

`scope` 是改到的模块，用仓库里现成的名字：`armilgrid`、`tools`、`tests`、`data`、`docs`、`web`、`skill`。跨模块可以省。

要求：

- 说明写这一次改了什么。"修了点东西"不算说明。
- 一行说不清，就空一行写正文：说清为什么改、否决了什么方案。
- 破坏性变更在 `type` 后加 `!`，正文第一段写「破坏性变更：……」。
- 一次提交只做一件事。格式化、重命名、改功能分三次提交。

```
feat(tools): 新增 apply，投递记录改由工具写入
fix(server): 上传同名文件时不再覆盖已有草稿
docs(readme): 补安装截图与三个自带库的说明
refactor(workspace): 投递记录不再随会话复制
```

提交前自己跑一遍 `python tools/check_commits.py --n 1`，CI 跑的是同一条命令。

历史上有一批提交是口语写的（`0.22.0 两种会话：对话与工作任务` 这种），不追溯：改写它们要重写历史，而两个 release tag 指在上面。规范从加进这个文件的那天起执行。

## 约定

- **一个文件一种语言。** 中英内容不要混在同一个文件里。参照 `README.md`（中文）/ `README.en.md`（英文）的配对方式：主文档中文，英文版加 `.en.md` 后缀。
- **示例要可复现。** 示例对话必须和 README 里当前记录的指令集一致。
- **更新 CHANGELOG。** 凡是用户可见的改动，都在 `[Unreleased]` 下的 `新增` / `变更` / `修复` 里补一条。

## 新增领域模板

`templates/` 一个领域一个文件，生成项目或课程时被当作起点骨架（现有 `web-fullstack.md`）。

1. 按 `<领域>.md` 新建，例如 `ai-data.md`、`devops.md`。
2. 每份模板写五块：领域与典型岗位、规范技术栈（含常见替代）、项目原型 3–5 个、典型里程碑 M1/M2/M3、课程切分模式。
3. 保持精简——模板是骨架，不是完整课程。
4. 没有匹配模板时 SKILL 会退回通用规则，所以模板始终是可选的，缺失也不会卡住生成。

## 本地验证

改完先自己跑一遍，CI 跑的是同一组东西：

```bash
python -m ruff check armilgrid tests
python -m unittest discover -s tests
python -m armilgrid eval
python -m armilgrid check
python tools/check_docs.py
python tools/check_commits.py --n 1
```

倒数第二条比对中英文档的章节结构：哪一边加了节、另一边没跟上，它会直接指出来。最后一条验提交信息的格式。

## Pull Request 检查清单

- [ ] 这次改动只解决一个明确的问题。
- [ ] 每个被改动的文件内部语言一致。
- [ ] 用户可见的改动已更新 `CHANGELOG.md`。
- [ ] PR 描述说明了*改了什么*和*为什么改*。

## 需要帮助

有疑问或想法还没把握，先开 issue —— 先讨论再动手，大家都省时间。
