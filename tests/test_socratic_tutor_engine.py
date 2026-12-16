from buddy.teaching.socratic_tutor_engine import Grade, SocraticTutorEngine


def make_session(engine, tenant="t1", student="s1"):
    engine.ingest_course_note(tenant_id=tenant, student_id=student, course_id="CS101",
        topic_name="Binary Search", content="The invariant preserves the candidate interval.",
        source_ref="owned:cs101/week2.md")
    return engine.start_session(tenant_id=tenant, student_id=student, course_id="CS101",
        topic_name="Binary Search", diagnostic_question="State the loop invariant.",
        expected_answer_key="candidate interval", progressive_hints=["Track the interval."],
        followup_question="How does the invariant change for lower_bound?",
        followup_answer_key="mid remains a candidate")


def test_ask_first_grounding_and_off_syllabus_guard(tmp_path):
    engine = SocraticTutorEngine(tmp_path / "tutor.db")
    off = engine.start_session(tenant_id="t1", student_id="s1", course_id="CS101",
        topic_name="Quantum Chromodynamics", diagnostic_question="Explain confinement.",
        expected_answer_key="quarks", progressive_hints=[], followup_question="New question",
        followup_answer_key="answer")
    assert off.state == "DIAGNOSE"
    session = make_session(engine)
    assert session.state == "ASK"
    assert session.citations == ("owned:cs101/week2.md",)


def test_confidence_illusion_and_progressive_hint(tmp_path):
    engine = SocraticTutorEngine(tmp_path / "tutor.db")
    session = make_session(engine)
    engine.submit_attempt(tenant_id="t1", student_id="s1", session_id=session.session_id, answer="Wrong")
    turn = engine.evaluate(tenant_id="t1", student_id="s1", session_id=session.session_id,
        confidence=5, self_verification="I checked the interval.", grader=lambda q,a,k: Grade(False))
    assert turn.state == "FEEDBACK"
    assert turn.hint_level_used == 1
    assert "Illusion of Knowing" in (turn.calibration_alert or "")


def test_underconfidence_is_recorded_and_new_problem_used(tmp_path):
    engine = SocraticTutorEngine(tmp_path / "tutor.db")
    session = make_session(engine)
    engine.submit_attempt(tenant_id="t1", student_id="s1", session_id=session.session_id, answer="Correct")
    turn = engine.evaluate(tenant_id="t1", student_id="s1", session_id=session.session_id,
        confidence=1, self_verification="Substituted endpoints.", grader=lambda q,a,k: Grade(True))
    assert turn.state == "ASK"
    assert "lower_bound" in turn.tutor_message
    assert turn.calibration_alert


def test_tenant_isolation_and_server_owned_grading(tmp_path):
    engine = SocraticTutorEngine(tmp_path / "tutor.db")
    session = make_session(engine, tenant="tenant-a", student="alice")
    try:
        engine.submit_attempt(tenant_id="tenant-b", student_id="alice", session_id=session.session_id, answer="x")
        assert False, "cross-tenant session access must fail"
    except KeyError:
        pass
    assert "grader" in engine.evaluate.__annotations__


def test_empty_self_check_cannot_be_graded(tmp_path):
    engine = SocraticTutorEngine(tmp_path / "tutor.db")
    session = make_session(engine)
    engine.submit_attempt(tenant_id="t1", student_id="s1", session_id=session.session_id, answer="answer")
    try:
        engine.evaluate(tenant_id="t1", student_id="s1", session_id=session.session_id,
            confidence=3, self_verification="", grader=lambda q,a,k: Grade(True))
        assert False, "empty self-check must be rejected"
    except ValueError:
        pass
