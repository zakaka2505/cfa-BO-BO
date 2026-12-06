"""CFA Level I practice quizzes (2027 curriculum topics).

Pick a subject, take a 10-15 question quiz, then submit to see your grade,
the correct answers and an explanation for each question.
Run with:  streamlit run app.py
"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from question_bank import ORDER, SUBJECTS

HISTORY = Path(__file__).parent / "results" / "history.json"
PASS_MARK = 70  # % target used for feedback (CFA does not publish its minimum passing score)
MIXED = "Mixed: all subjects"
LETTERS = "ABC"

st.set_page_config(page_title="CFA Level I Quiz", page_icon="📘", layout="centered")


# ---------------------------------------------------------------- helpers ---
def pool_for(subject: str, modules: list[str]) -> list[tuple[str, int]]:
    """All (subject, question index) pairs matching the selection."""
    subjects = ORDER if subject == MIXED else [subject]
    return [(s, i) for s in subjects for i, q in enumerate(SUBJECTS[s])
            if not modules or q["module"] in modules]


@st.cache_data
def load_history() -> list[dict]:
    if HISTORY.exists():
        try:
            return json.loads(HISTORY.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
    return []


def save_attempt(record: dict) -> None:
    history = load_history() + [record]
    HISTORY.parent.mkdir(exist_ok=True)
    HISTORY.write_text(json.dumps(history, indent=2), encoding="utf-8")
    load_history.clear()


def start_quiz(items: list[tuple[str, int]], label: str) -> None:
    st.session_state.quiz = items
    st.session_state.label = label
    st.session_state.submitted = False
    st.session_state.started = time.time()
    st.session_state.quiz_id = st.session_state.get("quiz_id", 0) + 1


# ---------------------------------------------------------------- sidebar ---
st.sidebar.title("📘 CFA Level I Quiz")
subject = st.sidebar.selectbox("Subject", ORDER + [MIXED])
module_options = sorted({q["module"] for s in (ORDER if subject == MIXED else [subject])
                         for q in SUBJECTS[s]},
                        key=lambda m: (int(m.split()[0][2:]) if m[:2] == "LM" else 0, m))
modules = st.sidebar.multiselect("Learning modules (optional, leave empty for all)", module_options)
pool = pool_for(subject, modules)
max_q = min(15, len(pool))
if max_q >= 10:
    n_questions = st.sidebar.slider("Number of questions", 10, max_q, min(12, max_q))
else:
    n_questions = max_q
    st.sidebar.info(f"Only {max_q} questions match these modules. The quiz will use all of them.")

if st.sidebar.button("▶ Start new quiz", type="primary", width="stretch", disabled=max_q == 0):
    start_quiz(random.sample(pool, n_questions), subject)
    st.rerun()

st.sidebar.caption(f"Question bank: {sum(len(v) for v in SUBJECTS.values())} questions in {len(ORDER)} subjects. "
                   "Each quiz draws a fresh random set, so retakes differ.")

tab_quiz, tab_progress = st.tabs(["Quiz", "My progress"])

# ------------------------------------------------------------------- quiz ---
def render_quiz() -> None:
    if "quiz" not in st.session_state:
        st.title("CFA Level I practice quizzes")
        st.markdown(
            "Choose a **subject** in the sidebar (and, if you like, specific **learning modules**), "
            "pick **10-15 questions** and press **Start new quiz**.\n\n"
            "Answer every question, then press **Submit and grade** at the end. You'll get your score, "
            "the correct answers and an explanation for each question.")
        rows = [{"Subject": s, "Questions in bank": len(SUBJECTS[s]),
                 "Learning modules covered": len({q['module'] for q in SUBJECTS[s]})} for s in ORDER]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Questions are original practice items written for this app to match the 2027 Level I "
                   "learning modules. They are not official CFA Institute or Schweser questions.")
        return

    quiz = st.session_state.quiz
    qid = st.session_state.quiz_id
    st.title(st.session_state.label)
    st.caption(f"{len(quiz)} questions · three options each · suggested exam pace about 90 seconds per question")

    if not st.session_state.submitted:
        with st.form(f"quiz_form_{qid}"):
            for n, (s, i) in enumerate(quiz, start=1):
                q = SUBJECTS[s][i]
                st.markdown(f"**Question {n}.** {q['question']}")
                st.radio(f"Answer to question {n}", range(3), index=None, key=f"q{qid}_{n}",
                         format_func=lambda k, o=q["options"]: f"{LETTERS[k]}. {o[k]}",
                         label_visibility="collapsed")
                st.divider()
            submitted = st.form_submit_button("✅ Submit and grade", type="primary", width="stretch")
        if submitted:
            answers = [st.session_state.get(f"q{qid}_{n}") for n in range(1, len(quiz) + 1)]
            unanswered = sum(a is None for a in answers)
            st.session_state.answers = answers
            st.session_state.submitted = True
            st.session_state.elapsed = time.time() - st.session_state.started
            correct = sum(a == SUBJECTS[s][i]["answer"] for a, (s, i) in zip(answers, quiz))
            save_attempt({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "subject": st.session_state.label,
                "questions": len(quiz), "correct": correct,
                "score_pct": round(100 * correct / len(quiz), 1),
                "minutes": round(st.session_state.elapsed / 60, 1),
                "unanswered": unanswered,
            })
            st.rerun()
        return

    # ---------------------------------------------------------- results ---
    answers = st.session_state.answers
    results = []
    for n, ((s, i), a) in enumerate(zip(quiz, answers), start=1):
        q = SUBJECTS[s][i]
        results.append({"n": n, "subject": s, "module": q["module"], "q": q, "given": a,
                        "correct": a == q["answer"]})
    score = sum(r["correct"] for r in results)
    pct = 100 * score / len(results)
    minutes, seconds = divmod(int(st.session_state.elapsed), 60)

    c1, c2, c3 = st.columns(3)
    c1.metric("Score", f"{score} / {len(results)}")
    c2.metric("Grade", f"{pct:.0f}%", f"{pct - PASS_MARK:+.0f} pts vs {PASS_MARK}% target")
    c3.metric("Time", f"{minutes}:{seconds:02d}", f"{st.session_state.elapsed / len(results):.0f} s per question",
              delta_color="off")
    if pct >= PASS_MARK:
        st.success(f"Well done: {pct:.0f}% is at or above the {PASS_MARK}% target.")
    else:
        st.warning(f"{pct:.0f}% is below the {PASS_MARK}% target. Review the explanations below, then retry the questions you missed.")
    if any(r["given"] is None for r in results):
        st.info(f"{sum(r['given'] is None for r in results)} question(s) were left unanswered and are marked wrong.")

    by_module = (pd.DataFrame([{"Learning module": f"{r['subject']} · {r['module']}" if st.session_state.label == MIXED
                                else r["module"], "Correct": int(r["correct"])} for r in results])
                 .groupby("Learning module")["Correct"].agg(["sum", "count"]).reset_index())
    by_module["Score"] = (100 * by_module["sum"] / by_module["count"]).round(0).astype(int).astype(str) + "%"
    by_module = by_module.rename(columns={"sum": "Correct", "count": "Questions"}).sort_values("Correct")
    with st.expander("Score by learning module (weakest first)", expanded=pct < PASS_MARK):
        st.dataframe(by_module, hide_index=True, width="stretch")

    b1, b2 = st.columns(2)
    missed = [(r["subject"], quiz[r["n"] - 1][1]) for r in results if not r["correct"]]
    if b1.button(f"🔁 Retry the {len(missed)} missed question(s)", disabled=not missed, width="stretch"):
        start_quiz(random.sample(missed, len(missed)), st.session_state.label + " (missed questions)")
        st.rerun()
    if b2.button("▶ New quiz, same settings", width="stretch", disabled=max_q == 0):
        start_quiz(random.sample(pool, n_questions), subject)
        st.rerun()

    st.subheader("Answers and explanations")
    show = st.radio("Show", ["All questions", "Only questions I got wrong"], horizontal=True)
    for r in results:
        if show != "All questions" and r["correct"]:
            continue
        q = r["q"]
        icon = "✅" if r["correct"] else "❌"
        st.markdown(f"{icon} **Question {r['n']}.** {q['question']}")
        for k, opt in enumerate(q["options"]):
            tag = ""
            if k == q["answer"]:
                tag = "  ← correct answer"
            if k == r["given"] and not r["correct"]:
                tag = "  ← your answer"
            line = f"{LETTERS[k]}. {opt}{tag}"
            st.markdown(f"- **{line}**" if k == q["answer"] else f"- {line}")
        if r["given"] is None:
            st.caption("You did not answer this question.")
        st.info(f"**Explanation:** {q['explanation']}")
        st.caption(f"{r['subject']} · {r['module']}")
        st.divider()


with tab_quiz:
    render_quiz()

# --------------------------------------------------------------- progress ---
with tab_progress:
    history = load_history()
    if not history:
        st.info("No quizzes taken yet. Your graded attempts will appear here.")
    else:
        df = pd.DataFrame(history)
        df["base"] = df["subject"].str.replace(" (missed questions)", "", regex=False)
        summary = (df.groupby("base")
                   .agg(Attempts=("score_pct", "size"), Average=("score_pct", "mean"),
                        Best=("score_pct", "max"), Latest=("score_pct", "last"))
                   .round(0).reset_index().rename(columns={"base": "Subject"}))
        st.subheader("By subject")
        st.dataframe(summary, hide_index=True, width="stretch")
        st.bar_chart(summary.set_index("Subject")["Average"], y_label="Average score (%)", horizontal=True)
        st.subheader("All attempts")
        st.dataframe(df.drop(columns="base").iloc[::-1], hide_index=True, width="stretch")
        if st.button("🗑 Clear my history"):
            HISTORY.unlink(missing_ok=True)
            load_history.clear()
            st.rerun()
