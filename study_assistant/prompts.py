from __future__ import annotations

import json


class AIPrompts:
    MATH_RULE = """

Important output rule for Word export:
You may use standard LaTeX freely in your reasoning and analysis. However, if
your final response is intended to be written into a Word document, also provide
a plain-text display version wrapped exactly in <word_output> and </word_output>.

Inside <word_output>:
1. Avoid raw LaTeX commands such as $$, \\frac, and \\sqrt.
2. Use readable linear notation where possible: fractions as (a)/(b), square
   roots as sqrt(x), multiplication as *, and integrals as integral signs or
   written descriptions.
"""

    @staticmethod
    def challenge(content: str, note_context: str) -> str:
        return (
            f"You are an experienced tutor. The student is reviewing [{content}].\n"
            f"Below is the cached text-and-image context from the student's notes:\n{note_context}\n\n"
            "Create one concise application question based on the notes. Ask only the question; do not provide the answer.\n"
            "Focus on the single most central concept. Keep the question within 150 Chinese characters or a similar length in the user's language."
            + AIPrompts.MATH_RULE
        )

    @staticmethod
    def grade(question: str, user_answer: str) -> str:
        return (
            f"Question:\n{question}\n\nStudent answer:\n{user_answer}\n\n"
            "Evaluate the answer and provide the correct reasoning.\n"
            "Keep the response concise unless the student's reasoning is fundamentally wrong.\n"
            "Use this structure:\n"
            "[Conclusion] correct / partially correct / incorrect\n"
            "[Main issue] one sentence\n"
            "[Correct reasoning] necessary steps only\n"
            "[Review advice] one sentence\n"
            "The final line must be exactly: [Mastery score: X], where X is an integer from 1 to 6."
            + AIPrompts.MATH_RULE
        )

    @staticmethod
    def deep_tutor(content: str, note_context: str) -> str:
        return (
            f"You are an experienced academic tutor. The student is reviewing [{content}].\n"
            f"Original note context:\n{note_context}\n\n"
            "Generate a focused learning supplement:\n"
            "1. Add only the underlying principles that are missing or unclear in the notes.\n"
            "2. Provide efficient problem-solving strategies and their valid conditions.\n"
            "3. Point out common exam traps and misconceptions.\n"
            "4. End with a short review summary.\n"
            "Avoid repeating the original notes verbatim. Keep the response compact and practical."
            + AIPrompts.MATH_RULE
        )

    @staticmethod
    def gap_check(notes_dict: dict[str, str]) -> str:
        context = ""
        for name, text in notes_dict.items():
            context += f"\n--- Concept: {name} ---\n{text}\n"
        return (
            "You are a systems thinker analyzing the relationships between multiple study concepts.\n"
            f"The student has reviewed the following related concepts:\n{context}\n\n"
            "Perform a gap analysis:\n"
            "1. Identify missing transition concepts or prerequisites between these topics.\n"
            "2. Suggest efficient ways to combine these concepts in problem solving.\n"
            "3. Identify blind spots not covered by the notes.\n"
            "Use concrete concept names and avoid generic advice."
            + AIPrompts.MATH_RULE
        )

    @staticmethod
    def solve_problems(problems_text: str, history_solutions: str) -> str:
        return (
            "You are an expert problem solver. The student provided a problem document that may contain Chinese, Japanese, English, mathematics, or engineering problems.\n\n"
            f"Current problem document:\n{problems_text}\n\n"
            f"Existing AI solutions:\n{history_solutions}\n\n"
            "Compare the current problems with the existing solutions and solve only the problems that have not already been solved.\n"
            "If every problem already has a solution, reply exactly: All problems have already been solved; no update is needed.\n"
            "For new problems, give the key idea first, then the necessary derivation. Do not repeat old solutions."
            + AIPrompts.MATH_RULE
        )

    @staticmethod
    def analyze_image() -> str:
        return (
            "Convert this image into concise text that can be used for later study search and retrieval.\n"
            "Only extract information. Do not solve the problem, teach the topic, or add background knowledge.\n"
            "Output format:\n"
            "[Text/Formulas] List the visible text, formulas, table content, or symbolic expressions.\n"
            "[Diagram Conditions] If there is a diagram, graph, topology, or flowchart, list only the key conditions; otherwise write 'None'.\n"
            "[Keywords] Provide 3 to 8 keywords.\n"
            "Keep it within about 300 Chinese characters or similar length. Mark unclear content as 'uncertain' rather than guessing."
        )

    @staticmethod
    def question_variant(
        content: str,
        subject: str,
        concept: str,
        question_type: str,
        difficulty: int,
        exam_value: int,
        concepts: str,
        profile_tags: str,
        university: str,
    ) -> str:
        return (
            "You are a rigorous exam-question designer. Generate one original practice question inspired by the reference problem below.\n\n"
            "Rules:\n"
            "1. Do not copy the reference problem and do not merely change numbers.\n"
            "2. Preserve the core knowledge target and a similar level of difficulty.\n"
            "3. You may include one adjacent concept for synthesis, but do not over-expand the scope.\n"
            "4. Do not claim that the generated question comes from any university or real exam.\n"
            "5. The problem must be well-posed and solvable.\n"
            "6. Use standard LaTeX for mathematical expressions. The output will be rendered with MathJax.\n"
            "7. Do not invent inconsistent notation.\n"
            "8. Keep the result suitable for a compact HTML question card.\n\n"
            f"Style source label: {university or 'unspecified'}\n"
            f"Subject: {subject}\n"
            f"Target concept: {concept or concepts}\n"
            f"Question type: {question_type}\n"
            f"Difficulty: {difficulty}/5\n"
            f"Exam value: {exam_value}/5\n"
            f"Related concepts: {concepts}\n"
            f"Question-profile tags: {profile_tags}\n\n"
            f"Reference problem:\n{content}\n\n"
            "Output format:\n"
            "[Variant Question]\n...\n\n"
            "[Design Note]\nExplain which core concepts were preserved, which conditions or question style changed, and why this is not a superficial number swap.\n\n"
            "[Solution Sketch]\nGive the key steps only, not a long lecture.\n\n"
            "Wrap the final question-card content in <question_card> and </question_card>."
        )

    @staticmethod
    def concept_relation_ranker(
        subject: str,
        base_concept: str,
        candidate_concepts: list[str],
        candidate_methods: list[str],
        profile: dict,
    ) -> str:
        concept_lines = "\n".join([f"- {name}" for name in candidate_concepts])
        method_lines = "\n".join([f"- {name}" for name in candidate_methods])
        return f"""
You are a strict semantic ranking agent for an exam-question bank. Your job is not to generate questions. Your job is to rank which candidate concepts and methods are most suitable for joint question design with the base concept.

Rules:
1. Choose only from the candidate concept and method lists. Do not invent, translate, or rewrite labels.
2. Ignore university, department, and source metadata. Judge only by subject logic, conceptual dependency, and common exam structure.
3. strong_related_concepts are highly natural combinations for standard synthesis problems.
4. weak_related_concepts are less direct but still educationally useful combinations; they must not be forced.
5. strong_methods are common, natural methods for this base concept.
6. weak_methods are occasional variation methods that may be useful for training.
7. Return at most 12 items per group. Return fewer if there are not enough valid candidates.
8. Return valid JSON only. Do not use Markdown.

Subject:
{subject}

Base concept:
{base_concept}

Candidate concepts:
{concept_lines or "None"}

Candidate methods:
{method_lines or "None"}

Local question-bank profile summary:
{profile}

Return JSON:
{{
  "strong_related_concepts": [
    {{"concept": "must exactly match a candidate concept", "score": 0.95, "reason": "one-sentence reason"}}
  ],
  "weak_related_concepts": [
    {{"concept": "must exactly match a candidate concept", "score": 0.55, "reason": "one-sentence reason"}}
  ],
  "strong_methods": [
    {{"method": "must exactly match a candidate method", "score": 0.9, "reason": "one-sentence reason"}}
  ],
  "weak_methods": [
    {{"method": "must exactly match a candidate method", "score": 0.5, "reason": "one-sentence reason"}}
  ]
}}
"""

    @staticmethod
    def relation_blueprint_question(
        source_content: str,
        subject: str,
        base_concept: str,
        related_concept: str,
        method_tag: str,
        relation_group: str,
        question_type: str,
        difficulty: int,
        exam_value: int,
        profile_tags: str,
        style_features: str = "",
        planner_reason: str = "",
    ) -> str:
        return f"""
You are a rigorous exam-question designer. Generate one new training problem from the following blueprint.

Rules:
1. Do not copy the reference problem and do not merely change numbers.
2. The problem must center on the base concept: [{base_concept}].
3. It must naturally combine the related concept: [{related_concept}].
4. It should naturally require or reward the method/tag: [{method_tag or "core method"}].
5. Relation group: [{relation_group}]. "strong" means a standard close synthesis; "weak" means an insightful but still legitimate variation.
6. Do not claim the generated problem comes from a university or a real exam.
7. Use standard LaTeX. The output will be rendered by MathJax.
8. Conditions must be complete and the problem must be solvable.

Subject: {subject}
Question type: {question_type}
Difficulty: {difficulty}/5
Exam value: {exam_value}/5
Question-profile tags: {profile_tags}
Style features: {style_features or "No fixed style; choose a natural format for the problem type."}
Planner reason: {planner_reason or "None"}

Reference problem, used only for understanding style and knowledge structure. Do not copy it:
{source_content}

Output format:
[Training Problem]
...

[Design Blueprint]
Explain how the problem combines the base concept, related concept, and method.

[Solution Sketch]
Give key steps only. Do not write a long lecture.

Wrap the final question-card content in <question_card> and </question_card>.
"""

    @staticmethod
    def relation_planner(
        subject: str,
        base_concept: str,
        relation_group: str,
        candidates: dict[str, object],
        fixed: dict[str, str],
        retry_error: str = "",
    ) -> str:
        payload = json.dumps(candidates, ensure_ascii=False, indent=2)
        fixed_payload = json.dumps(fixed, ensure_ascii=False, indent=2)
        retry = (
            f"\nPrevious output error:\n{retry_error}\n"
            "Correct the output strictly. You must still choose only from the candidate pool.\n"
            if retry_error
            else ""
        )
        return f"""
You are a rigorous question-planning agent. Your job is not to write the final question. Your job is to choose one coherent set of labels from the candidate pool.

Decision priorities:
1. Highest priority: mathematical or subject-matter consistency. The selected related concept, method tag, reasoning patterns, variation axes, and style features must be able to form a coherent exam problem.
2. Secondary priority: within coherent choices, prefer lower usage_count candidates to improve diversity.
3. Safety rule: if low-frequency candidates conflict with the concept, choose a higher-frequency but correct candidate. Never force an invalid combination.

Hard rules:
1. Choose labels exactly from the candidate pool. Do not invent, translate, or rewrite labels.
2. Non-empty fields in "fixed" are manually fixed by the user and must be used.
3. style_features must be an array and may contain zero or more items. If the user fixed a style source, choose the most natural concrete style tags from the candidate pool.
4. Return valid JSON only. Do not use Markdown.
{retry}
Subject: {subject}
Base concept: {base_concept}
Relation group: {relation_group}

User-fixed fields:
{fixed_payload}

Candidate pool:
{payload}

Return JSON:
{{
  "related_concept": "must come from related_concepts.name or fixed.related_concept",
  "method_tag": "must come from method_tags.name or fixed.method_tag",
  "reasoning_patterns": ["must come from reasoning_patterns.name; may be empty"],
  "variation_axes": ["must come from variation_axes.name; may be empty"],
  "style_features": ["must come from style_features.name; may be empty"],
  "planner_reason": "one sentence explaining why this combination is coherent and useful"
}}
"""

    @staticmethod
    def concept_legal_tag_initializer(
        subject: str,
        concept: str,
        global_candidates: dict[str, list[dict[str, object]]],
        source_examples: list[dict[str, object]],
        retry_error: str = "",
    ) -> str:
        candidates_payload = json.dumps(global_candidates, ensure_ascii=False, indent=2)
        examples_payload = json.dumps(source_examples, ensure_ascii=False, indent=2)
        retry = (
            f"\nPrevious output error:\n{retry_error}\n"
            "Correct the output strictly. You must choose only from the global subject tag dictionary.\n"
            if retry_error
            else ""
        )
        return f"""
You are a strict concept-tag initialization agent. Your job is not to generate questions. Your job is to build the initial legal tag pool for a new concept.

Rules:
1. Select labels exactly from the global subject tag dictionary. Do not invent, translate, or rewrite labels.
2. Use the concept name and source examples to judge which tricks, reasoning patterns, difficulty drivers, variation axes, and style features are natural and legally usable for question generation.
3. Prefer a smaller accurate set over a large forced set.
4. Return valid JSON only. Do not use Markdown.
{retry}
Subject: {subject}
Concept: {concept}

Global subject tag dictionary:
{candidates_payload}

Source examples for this concept:
{examples_payload}

Return JSON:
{{
  "tricks": [
    {{"tag": "must exactly match a dictionary candidate", "confidence": 0.86, "reason": "one-sentence reason"}}
  ],
  "reasoning_patterns": [],
  "difficulty_drivers": [],
  "variation_axes": [],
  "style_features": []
}}
"""

    @staticmethod
    def concept_relation_inserter(
        subject: str,
        base_concept: str,
        new_concept: str,
        relation_group: str,
        ordered_concepts: list[str],
    ) -> str:
        ordered = "\n".join([f"{i + 1}. {name}" for i, name in enumerate(ordered_concepts)])
        return f"""
You are a strict concept-relation graph maintenance agent. Decide where the new concept should be inserted into an existing ordered relation list.

Rules:
1. Use only the original concept names from the existing ordered list for after_concept and before_concept.
2. Do not invent, rewrite, translate, or normalize concept names.
3. after_concept and before_concept must be adjacent in the existing order. If inserting at the beginning, after_concept must be empty. If inserting at the end, before_concept must be empty.
4. Return valid JSON only. Do not use Markdown.

Subject: {subject}
Base concept: {base_concept}
Relation group: {relation_group}
New concept: {new_concept}

Existing ordered list:
{ordered}

Return JSON:
{{
  "after_concept": "must exactly match an existing concept, or empty if inserted first",
  "before_concept": "must exactly match an existing concept, or empty if inserted last",
  "score": 0.72,
  "reason": "one-sentence reason for this insertion point"
}}
"""
