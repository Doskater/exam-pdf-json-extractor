import unittest
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from exam_pdf_extractor.parsing import (
    PageRecord,
    TextLine,
    extract_answer_key,
    extract_questions,
    parse_options,
)


class ParsingTests(unittest.TestCase):
    def test_parse_lettered_options(self):
        prompt, options = parse_options("What is 2 + 2? A) 3 B) 4 C) 5 D) 6")

        self.assertEqual(prompt, "What is 2 + 2?")
        self.assertEqual(options[1], {"label": "B", "text": "4"})

    def test_extract_answer_key_rows(self):
        pages = [
            PageRecord(
                page=73,
                width=612,
                height=792,
                rotation=0,
                text="English Scoring Key\n1 C CSE\n2 G CSE\n",
                text_source="embedded",
                text_chars=36,
                image_count=0,
                drawing_count=0,
                lines=[],
            )
        ]

        key = extract_answer_key(pages)

        self.assertEqual(key["english:1"]["value"], "C")
        self.assertEqual(key["english:2"]["value"], "G")

    def test_extract_numeric_question_from_lines(self):
        pages = [
            PageRecord(
                page=1,
                width=612,
                height=792,
                rotation=0,
                text="ENGLISH TEST\n1. Which choice is best?\nA. Alpha\nB. Beta\nC. Gamma\nD. Delta",
                text_source="embedded",
                text_chars=80,
                image_count=0,
                drawing_count=0,
                lines=[
                    TextLine("ENGLISH TEST", 1, (100, 40, 300, 55)),
                    TextLine("1. Which choice is best?", 1, (42, 80, 260, 92)),
                    TextLine("A. Alpha", 1, (60, 100, 160, 112)),
                    TextLine("B. Beta", 1, (60, 116, 160, 128)),
                    TextLine("C. Gamma", 1, (60, 132, 160, 144)),
                    TextLine("D. Delta", 1, (60, 148, 160, 160)),
                ],
            )
        ]

        questions = extract_questions("sample", pages)

        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["number"], "1")
        self.assertEqual(len(questions[0]["options"]), 4)


if __name__ == "__main__":
    unittest.main()
