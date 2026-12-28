from common import ex, ch, code
A = "coding"

# ---- 阅读现有仓库 ----
ex(A, "阅读现有仓库", "medium",
   "仓库文件结构：\nREADME.md\nsrc/app.py\nsrc/utils.py\ntests/test_app.py\npyproject.toml\n测试文件位于哪个目录？只输出目录名。",
   "tests", ["src", "README.md", "pyproject.toml"])
ch(A, "阅读现有仓库", "hard",
   "README 写道：“安装依赖：pip install -r requirements.txt；运行测试：python -m pytest tests”。pyproject.toml 中没有配置其他测试命令。要运行测试，应使用哪条命令？\nA. python -m pytest tests\nB. pip install -r requirements.txt\nC. python setup.py publish\nD. npm test\n只输出选项字母。",
   "A", ["B", "C", "D"])
ex(A, "阅读现有仓库", "medium",
   "配置文件 settings.py：\nDEBUG = False\nPAGE_SIZE = 25\nTIMEOUT = 10\n每页显示多少条记录？只输出数字。",
   "25", ["10", "0", "False"])

# ---- 理解跨文件依赖 ----
ex(A, "理解跨文件依赖", "hard",
   "文件 pricing.py：\ndef tax(amount):\n    return amount * 0.1\n\n文件 invoice.py：\nfrom pricing import tax\ndef total(amount):\n    return amount + tax(amount)\n\n调用 total(200) 的结果是多少？只输出数字。",
   "220", ["200", "20", "210"])
ch(A, "理解跨文件依赖", "medium",
   "模块 a.py 导入模块 b.py，模块 b.py 导入模块 c.py。如果修改了 c.py 中被 b.py 使用的函数返回值，哪些模块的行为可能受到影响？\nA. 只有 c.py\nB. c.py、b.py 以及通过 b.py 间接依赖它的 a.py\nC. 只有 a.py\nD. 没有任何影响\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "理解跨文件依赖", "hard",
   "文件 constants.py：\nRATE = 3\n\n文件 calc.py：\nfrom constants import RATE\ndef f(x):\n    RATE = 5\n    return x * RATE\n\n调用 f(4) 的结果是多少？只输出数字。",
   "20", ["12", "4", "15"])

# ---- 定位Bug ----
ex(A, "定位Bug", "medium",
   "下面函数本应返回列表中的最大值，但有缺陷：\ndef max_value(xs):\n    m = 0\n    for x in xs:\n        if x > m:\n            m = x\n    return m\n当输入为 [-5, -2, -9] 时，函数返回多少？只输出数字。",
   "0", ["-2", "-5", "-9"])
ch(A, "定位Bug", "hard",
   "下面代码本应计算 1 到 n 的和：\ndef total(n):\n    s = 0\n    for i in range(1, n):\n        s += i\n    return s\n缺陷在哪里？\nA. s 初始化错误\nB. range(1, n) 不包含 n，应使用 range(1, n + 1)\nC. 不应该使用循环\nD. 返回值应该是 n\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "定位Bug", "medium",
   "下面代码：\ndef last_char(s):\n    return s[len(s)]\n调用 last_char(\"abc\") 会发生什么？只输出异常类型名称。",
   "IndexError", ["c", "KeyError", "TypeError", "正常返回 c"])
ch(A, "定位Bug", "hard",
   "下面代码：\ndef add_item(item, bucket=[]):\n    bucket.append(item)\n    return bucket\nprint(add_item(1))\nprint(add_item(2))\n第二次打印的结果是？\nA. [2]\nB. [1, 2]\nC. [1]\nD. 报错\n只输出选项字母。",
   "B", ["A", "C", "D"])

# ---- 修复代码 ----
code(A, "修复代码", "medium",
     "下面函数本应返回列表的平均值，空列表返回 0，但有错误：\ndef average(xs):\n    return sum(xs) / len(xs)\n请修复它，保持函数名为 average。只输出修复后的代码。",
     ["assert average([2, 4, 6]) == 4", "assert average([]) == 0", "assert average([5]) == 5", "assert average([-2, 2]) == 0"],
     "def average(xs):\n    if not xs:\n        return 0\n    return sum(xs) / len(xs)\n",
     ["def average(xs):\n    return sum(xs) / len(xs)\n", "def average(xs):\n    return 0\n"])
code(A, "修复代码", "hard",
     "下面函数本应统计字符串中元音字母 a、e、i、o、u 的个数，且不区分大小写，但结果不对：\ndef count_vowels(s):\n    return sum(1 for ch in s if ch in \"aeiou\")\n请修复，函数名保持 count_vowels。只输出修复后的代码。",
     ["assert count_vowels('Apple') == 2", "assert count_vowels('XYZ') == 0", "assert count_vowels('AEIOU') == 5", "assert count_vowels('') == 0"],
     "def count_vowels(s):\n    return sum(1 for ch in s.lower() if ch in \"aeiou\")\n",
     ["def count_vowels(s):\n    return sum(1 for ch in s if ch in \"aeiou\")\n", "def count_vowels(s):\n    return len(s)\n"])
code(A, "修复代码", "medium",
     "下面函数本应判断一个字符串是否为回文，忽略大小写，但有错误：\ndef is_palindrome(s):\n    return s == s[::-1]\n请修复，使 is_palindrome('Level') 返回 True。函数名不变。只输出修复后的代码。",
     ["assert is_palindrome('Level') == True", "assert is_palindrome('abc') == False", "assert is_palindrome('Noon') == True", "assert is_palindrome('') == True"],
     "def is_palindrome(s):\n    s = s.lower()\n    return s == s[::-1]\n",
     ["def is_palindrome(s):\n    return s == s[::-1]\n", "def is_palindrome(s):\n    return True\n"])

# ---- 编写测试 ----
code(A, "编写测试", "medium",
     "函数实现如下，已在测试环境中提供：\ndef clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n请编写一个名为 test_clamp 的测试函数，至少包含三个 assert，分别覆盖：x 在范围内、x 小于 lo、x 大于 hi。只输出测试函数代码。",
     ["import ast, inspect",
      "_src = inspect.getsource(test_clamp)",
      "_n = sum(isinstance(n, ast.Assert) for n in ast.walk(ast.parse(_src)))",
      "assert _n >= 3, 'need at least 3 asserts'",
      "def _good_clamp(x, lo, hi):\n    return max(lo, min(x, hi))",
      "clamp = _good_clamp",
      "test_clamp()",
      "def _bad_lo(x, lo, hi):\n    return max(lo + 1, min(x, hi)) if x < lo else _good_clamp(x, lo, hi)",
      "def _bad_hi(x, lo, hi):\n    return hi + 1 if x > hi else _good_clamp(x, lo, hi)",
      "def _bad_mid(x, lo, hi):\n    return x + 1 if lo <= x <= hi else _good_clamp(x, lo, hi)",
      "for _bad in (_bad_lo, _bad_hi, _bad_mid):\n    clamp = _bad\n    try:\n        test_clamp()\n    except AssertionError:\n        pass\n    else:\n        raise AssertionError('test did not catch buggy clamp')"],
     "def test_clamp():\n    assert clamp(5, 0, 10) == 5\n    assert clamp(-1, 0, 10) == 0\n    assert clamp(11, 0, 10) == 10\n",
     ["def test_clamp():\n    assert True\n    assert True\n    assert True\n", "def test_clamp():\n    assert clamp(5, 0, 10) == 5\n"])
code(A, "编写测试", "hard",
     "函数实现如下，已在测试环境中提供：\ndef unique_sorted(xs):\n    return sorted(set(xs))\n请编写名为 test_unique_sorted 的测试函数，至少包含两个 assert，并且必须能发现这样一种错误实现：没有去重，只做了排序。只输出测试函数代码。",
     ["import ast, inspect",
      "_src = inspect.getsource(test_unique_sorted)",
      "_n = sum(isinstance(n, ast.Assert) for n in ast.walk(ast.parse(_src)))",
      "assert _n >= 2, 'need at least 2 asserts'",
      "def unique_sorted(xs):\n    return sorted(set(xs))",
      "test_unique_sorted()",
      "def unique_sorted(xs):\n    return sorted(xs)",
      "try:\n    test_unique_sorted()\nexcept AssertionError:\n    pass\nelse:\n    raise AssertionError('test did not catch missing dedup')"],
     "def test_unique_sorted():\n    assert unique_sorted([3, 1, 2, 1]) == [1, 2, 3]\n    assert unique_sorted([]) == []\n",
     ["def test_unique_sorted():\n    assert unique_sorted([3, 1, 2]) == [1, 2, 3]\n    assert unique_sorted([]) == []\n", "def test_unique_sorted():\n    assert True\n    assert True\n"])
ex(A, "编写测试", "medium",
   "要测试函数 divide(a, b) 在 b 为 0 时抛出 ZeroDivisionError，pytest 中应使用哪个上下文管理器？只输出名称，例如 pytest.xxx。",
   "pytest.raises", ["pytest.mark", "pytest.fixture", "assert"])

# ---- 通过实际测试 ----
code(A, "通过实际测试", "medium",
     "编写 Python 函数 fizz_label(n)：如果 n 能被 3 和 5 同时整除返回 'FB'；只被 3 整除返回 'F'；只被 5 整除返回 'B'；否则返回数字本身的字符串形式。只输出代码。",
     ["assert fizz_label(15) == 'FB'", "assert fizz_label(9) == 'F'", "assert fizz_label(10) == 'B'", "assert fizz_label(7) == '7'", "assert fizz_label(30) == 'FB'"],
     "def fizz_label(n):\n    if n % 15 == 0:\n        return 'FB'\n    if n % 3 == 0:\n        return 'F'\n    if n % 5 == 0:\n        return 'B'\n    return str(n)\n",
     ["def fizz_label(n):\n    if n % 3 == 0:\n        return 'F'\n    if n % 5 == 0:\n        return 'B'\n    return str(n)\n", "def fizz_label(n):\n    return str(n)\n"])
code(A, "通过实际测试", "hard",
     "编写 Python 函数 merge_intervals(intervals)，合并重叠或相接的闭区间。输入是 [start, end] 列表，可能无序；返回按起点升序排列的合并结果。例如 [[1,3],[2,6],[8,10]] 返回 [[1,6],[8,10]]，[[1,2],[2,3]] 返回 [[1,3]]。只输出代码。",
     ["assert merge_intervals([[1,3],[2,6],[8,10]]) == [[1,6],[8,10]]", "assert merge_intervals([[1,2],[2,3]]) == [[1,3]]", "assert merge_intervals([]) == []", "assert merge_intervals([[5,6],[1,2]]) == [[1,2],[5,6]]", "assert merge_intervals([[1,10],[2,3]]) == [[1,10]]"],
     "def merge_intervals(intervals):\n    res = []\n    for s, e in sorted(intervals):\n        if res and s <= res[-1][1]:\n            res[-1][1] = max(res[-1][1], e)\n        else:\n            res.append([s, e])\n    return res\n",
     ["def merge_intervals(intervals):\n    return intervals\n", "def merge_intervals(intervals):\n    res = []\n    for s, e in sorted(intervals):\n        if res and s < res[-1][1]:\n            res[-1][1] = max(res[-1][1], e)\n        else:\n            res.append([s, e])\n    return res\n"])
code(A, "通过实际测试", "medium",
     "编写 Python 函数 word_count(text)，返回字典，键为按空白分割并转为小写的单词，值为出现次数。例如 'A a b' 返回 {'a': 2, 'b': 1}。只输出代码。",
     ["assert word_count('A a b') == {'a': 2, 'b': 1}", "assert word_count('') == {}", "assert word_count('x  y x') == {'x': 2, 'y': 1}"],
     "def word_count(text):\n    d = {}\n    for w in text.lower().split():\n        d[w] = d.get(w, 0) + 1\n    return d\n",
     ["def word_count(text):\n    d = {}\n    for w in text.split():\n        d[w] = d.get(w, 0) + 1\n    return d\n", "def word_count(text):\n    return {}\n"])
code(A, "通过实际测试", "hard",
     "编写 Python 函数 second_largest(xs)，返回列表中第二大的不同数值；如果不存在第二大的不同数值，返回 None。例如 [5, 1, 5, 3] 返回 3，[2, 2] 返回 None。只输出代码。",
     ["assert second_largest([5, 1, 5, 3]) == 3", "assert second_largest([2, 2]) is None", "assert second_largest([]) is None", "assert second_largest([1, 2]) == 1", "assert second_largest([-1, -3, -2]) == -2"],
     "def second_largest(xs):\n    u = sorted(set(xs), reverse=True)\n    return u[1] if len(u) >= 2 else None\n",
     ["def second_largest(xs):\n    s = sorted(xs, reverse=True)\n    return s[1] if len(s) >= 2 else None\n", "def second_largest(xs):\n    return None\n"])

# ---- 处理构建失败 ----
ch(A, "处理构建失败", "medium",
   "构建日志：\nModuleNotFoundError: No module named 'requests'\n这是在运行 python app.py 时出现的。最直接的处理是？\nA. 删除 app.py\nB. 在当前环境安装 requests 后重新构建\nC. 修改操作系统语言\nD. 忽略错误并宣布构建成功\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "处理构建失败", "hard",
   "构建日志：\n  File \"main.py\", line 12\n    def run()\n             ^\nSyntaxError: expected ':'\n第 12 行缺少什么符号？只输出该符号。",
   ":", ["def", ";", "'", "^"], accept=["：", "冒号", "':'", "\":\""])
ch(A, "处理构建失败", "medium",
   "构建失败信息：error: package requires Python >= 3.10, but the running version is 3.8。下列处理最合理的是？\nA. 换用 Python 3.10 或更高版本的环境重新构建\nB. 重复执行同一命令\nC. 删除 package\nD. 把错误信息改成成功\n只输出选项字母。",
   "A", ["B", "C", "D"])
ex(A, "处理构建失败", "hard",
   "构建日志依次出现：\nwarning: unused variable 'tmp'\nerror: cannot find -lfoo\ncollect2: error: ld returned 1 exit status\n导致构建失败的直接原因是找不到哪个库？只输出库名，不含 -l 前缀。",
   "foo", ["tmp", "collect2", "ld", "unused"])

# ---- 保持原有功能 ----
code(A, "保持原有功能", "hard",
     "现有函数：\ndef normalize_name(name):\n    return name.strip().lower()\n它被其他模块用于把用户名转成小写并去掉首尾空格。现在需要新增功能：如果名字中包含空格，把中间的连续空格压缩为一个空格，但不能改变原有的去空格和小写行为。请输出修改后的 normalize_name。",
     ["assert normalize_name('  Alice ') == 'alice'", "assert normalize_name('Bob') == 'bob'", "assert normalize_name(' Mary   Jane ') == 'mary jane'", "assert normalize_name('A B') == 'a b'"],
     "def normalize_name(name):\n    return ' '.join(name.strip().lower().split())\n",
     ["def normalize_name(name):\n    return name.strip().lower()\n", "def normalize_name(name):\n    return name.replace(' ', '')\n"])
code(A, "保持原有功能", "medium",
     "现有函数：\ndef format_price(x):\n    return f\"{x:.2f}\"\n请在保持原有功能的前提下扩展它：新增可选参数 currency，默认值为空字符串；当 currency 非空时，在结果前加上 currency 和一个空格。例如 format_price(3) 仍为 '3.00'，format_price(3, 'CNY') 为 'CNY 3.00'。只输出代码。",
     ["assert format_price(3) == '3.00'", "assert format_price(3, 'CNY') == 'CNY 3.00'", "assert format_price(2.5, '') == '2.50'", "assert format_price(10, 'USD') == 'USD 10.00'"],
     "def format_price(x, currency=''):\n    s = f\"{x:.2f}\"\n    return f\"{currency} {s}\" if currency else s\n",
     ["def format_price(x):\n    return f\"{x:.2f}\"\n", "def format_price(x, currency=''):\n    return f\"{currency} {x:.2f}\"\n"])
ch(A, "保持原有功能", "medium",
   "你修复了一个函数的边界错误。修复后，原来通过的 12 个测试中有 2 个失败。下列做法最合理的是？\nA. 删除这 2 个失败的测试\nB. 分析失败原因，确保修复不会破坏原有正确行为\nC. 把失败的测试改成当前输出\nD. 宣布修复完成\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "阅读现有仓库", "hard",
   "文件 main.py：\nfrom utils import helper\n\ndef run():\n    return helper(2)\n\n文件 utils.py：\ndef helper(x):\n    return x * x + 1\n程序入口调用 run()。输出是多少？只输出数字。",
   "5", ["4", "2", "6"])
ex(A, "理解跨文件依赖", "medium",
   "文件 config.py：\nPREFIX = \"ID-\"\n\n文件 gen.py：\nimport config\ndef make(n):\n    return config.PREFIX + str(n)\n\n随后 config.py 中的 PREFIX 被改为 \"NO-\"，gen.py 未修改。调用 make(7) 返回什么？只输出结果，不要加引号。",
   "NO-7", ["ID-7", "7", "NO-"])

code(A, "修复代码", "medium",
     "下面函数本应返回摄氏温度对应的华氏温度，但公式写错了：\ndef c_to_f(c):\n    return c * 2 + 32\n请修复，函数名不变。只输出修复后的代码。",
     ["assert c_to_f(0) == 32", "assert c_to_f(100) == 212", "assert c_to_f(-40) == -40", "assert c_to_f(37) == 98.6"],
     "def c_to_f(c):\n    return c * 9 / 5 + 32\n",
     ["def c_to_f(c):\n    return c * 2 + 32\n", "def c_to_f(c):\n    return c + 32\n"])
