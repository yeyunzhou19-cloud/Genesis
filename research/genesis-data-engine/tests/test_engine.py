"""Tests for Genesis Data Engine v0.1. Run: python3 -m unittest discover -s tests -v"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "..", "genesis-core-selection", "round4", "evaluation"))

from gde.engine import check_row, classify_source, grade_row  # noqa: E402
from gde.solvers import recompute  # noqa: E402

MUL_Q = "There are 25 boxes and each box holds 4 apples. How many apples are there in total?"
ADD_Q = "Ana has 220 books. Sam gives Ana 203 more books. How many books does Ana have now?"
USER_EXAMPLE = "25 × 4 = 80，因为25加了三次，最终答案是100。"


def row(q, ref, completion, task="math_word_mul", **kw):
    d = {"task_category": task, "input": q, "reference_answer": ref, "completion": completion,
         "license": "CC0-1.0 (self-constructed)", "target_source": "teacher1_full_output",
         "teacher_model": "test/teacher"}
    d.update(kw)
    return d


def grade(r):
    chk = check_row(r)
    return grade_row(chk, classify_source(r), None)[0], chk


class TestKnownBug(unittest.TestCase):
    def test_historical_checker_has_the_bug(self):
        # Documents the bug in the historical checker; that file is intentionally left unchanged.
        from verify2 import verify_content
        self.assertTrue(verify_content(USER_EXAMPLE, "100", "math_word_mul")["correct"])

    def test_user_example_is_not_highest_quality(self):
        g, chk = grade(row(MUL_Q, "100", USER_EXAMPLE))
        self.assertEqual(chk["answer_status"], "correct")  # the final answer really is 100
        self.assertTrue(chk["wrong_equations"], "25 x 4 = 80 must be detected as a wrong equation")
        self.assertNotEqual(g, "S")
        self.assertEqual(g, "F")

    def test_wrong_intermediate_equation_with_correct_final_answer(self):
        g, chk = grade(row(MUL_Q, "100", "25 × 4 = 80\nAnswer: 100"))
        self.assertEqual(chk["answer_status"], "correct")
        self.assertNotEqual(g, "S")
        self.assertEqual(g, "F")

    def test_wrong_intermediate_equation_latex(self):
        g, chk = grade(row(MUL_Q, "100", "\[ 25 \text{ boxes} \times 4 \text{ apples/box} = 90 \text{ apples} \]\nAnswer: 100"))
        self.assertNotEqual(g, "S")

    def test_correct_equation_but_wrong_method_contradicts_result(self):
        # 25 + 4 = 29 is arithmetically right but is not the asked product; final answer says 100
        g, chk = grade(row(MUL_Q, "100", "25 + 4 = 29\nAnswer: 100"))
        self.assertNotEqual(g, "S")

    def test_fully_correct_worked_example_is_S(self):
        g, chk = grade(row(MUL_Q, "100", "25 × 4 = 100\nAnswer: 100"))
        self.assertEqual(chk["step_status"], "all_steps_checked")
        self.assertEqual(g, "S")

    def test_user_multistep_example_is_S(self):
        q = "There are 125 boxes and each box holds 16 apples. How many apples are there in total?"
        g, chk = grade(row(q, "2000", "16 = 8 × 2\n125 × 8 = 1000\n1000 × 2 = 2000\nAnswer: 2000"))
        self.assertEqual(len(chk["equations"]), 3)
        self.assertEqual(g, "S")

    def test_unchecked_reasoning_blocks_S(self):
        g, chk = grade(row(MUL_Q, "100", "25 × 4 = 100，因为25加了三次，最终答案是100。"))
        self.assertEqual(chk["answer_status"], "correct")
        self.assertTrue(chk["unchecked_reasoning"])
        self.assertEqual(g, "B")

    def test_last_number_is_not_taken_as_answer(self):
        # final answer stated first, a different number later: must not be graded correct by the last number
        g, chk = grade(row(ADD_Q, "423", "Answer: 420\nNote: 220 + 203 would be 423."))
        self.assertNotEqual(chk["answer_status"], "correct")
        self.assertNotEqual(g, "S")


class TestLayers(unittest.TestCase):
    def test_reference_recomputation(self):
        self.assertEqual(recompute("math_word_add", ADD_Q)["answer"], "423")
        self.assertEqual(recompute("math_word_mul", MUL_Q)["answer"], "100")
        self.assertEqual(recompute("code_output", "What does this Python code print?\n\nx = 6\ny = 23\nprint(x - y)")["answer"], "-17")
        self.assertEqual(recompute("logic_ordering", "Mia is taller than Ava. Sam is taller than Mia. Who is the shortest?")["answer"], "Ava")
        self.assertEqual(recompute("instruction_format", "Here is a list: brown, green, gray, blue. Write the list in reverse order as a comma-separated list on the answer line, with no extra words.")["answer"], "blue, gray, green, brown")
        self.assertEqual(recompute("sql_query", "select 1")["status"], "not_implemented")

    def test_answer_only_program_row_is_B(self):
        g, _ = grade(row(ADD_Q, "423", "Answer: 423", task="math_word_add", target_source="program_reference_answer", teacher_model=None))
        self.assertEqual(g, "B")

    def test_wrong_final_answer_is_F(self):
        g, _ = grade(row(ADD_Q, "423", "Answer: 420", task="math_word_add"))
        self.assertEqual(g, "F")

    def test_agreement_is_not_proof(self):
        r = row(ADD_Q, "423", "", task="math_word_add")
        chk = check_row(r)
        g, reasons = grade_row(chk, classify_source(r), {"agreeing_teachers": 3})
        self.assertEqual(g, "C")

    def test_source_classification(self):
        self.assertEqual(classify_source({"target_source": "program_reference_answer", "license": "CC0-1.0"})["source_class"],
                         "program_generated_verifiable")
        s = classify_source({"target_source": "teacher1_full_output", "teacher_model": "Qwen/Qwen3-0.6B", "license": "CC0-1.0"})
        self.assertEqual(s["source_policy"], "use_only_after_verification")
        self.assertEqual(classify_source({"target_source": "teacher1_full_output", "teacher_model": "x"})["source_policy"], "quarantine")

    def test_wrong_logic_claim(self):
        q = "Mia is taller than Ava. Sam is taller than Mia. Who is the shortest?"
        g, chk = grade(row(q, "Ava", "Ava is taller than Mia. The shortest is Ava.\nAnswer: Ava", task="logic_ordering"))
        self.assertTrue(chk["wrong_claims"])
        self.assertEqual(g, "F")


class TestProgramExplanations(unittest.TestCase):
    def test_group_F_rows_are_S(self):
        p = os.path.join(ROOT, "..", "genesis-core-selection", "round2", "datasets", "groups", "group_F.jsonl")
        grades = set()
        with open(p) as f:
            for line in f:
                grades.add(grade(json.loads(line))[0])
        self.assertEqual(grades, {"S"})


if __name__ == "__main__":
    unittest.main()
