"""Regression pairs for false claims and nearby supported statements."""

from unittest import TestCase

from repograph.chat import render
from repograph.reliability import consistent


def excerpt(code, line=1, path="lib.ts"):
    return dict(file=path, first_line=line, name="run", snippet=code)


class AnswerIntegrityTest(TestCase):
    def test_exception_is_not_returned(self):
        source = excerpt(
            "try:\n    return run()\nexcept ValueError:\n    raise", path="a.py"
        )
        self.assertFalse(consistent("It returns the last raised exception.", [source]))
        self.assertTrue(consistent("It raises the exception.", [source]))
        self.assertTrue(consistent("It returns the error.", [excerpt("return err;")]))
        self.assertTrue(
            consistent("It returns the error code.", [excerpt("return error.code")])
        )

    def test_default_requires_its_own_guard(self):
        claim = "If opt.limit is not set, it defaults to 10."
        self.assertFalse(consistent(claim, [excerpt("if (size < 5) { size = 10 }")]))
        self.assertTrue(consistent(claim, [excerpt("size = opt.limit ?? 10")]))
        self.assertTrue(consistent(claim, [excerpt("if (!opt.limit) { size = 10 }")]))

    def test_rethrow_message_requires_message_evidence(self):
        claim = "The error is caught and re-thrown with a specific message."
        self.assertFalse(consistent(claim, [excerpt("catch (e) { throw e }")]))
        self.assertTrue(
            consistent(claim, [excerpt("catch (e) { throw new Error('invalid') }")])
        )

    def test_catch_and_throw_in_different_hits(self):
        claim = "It catches the error and rethrows it."
        self.assertFalse(
            consistent(claim, [excerpt("catch (e) { log(e) }"), excerpt("throw e")])
        )
        self.assertTrue(consistent(claim, [excerpt("catch (e) { throw e }")]))

    def test_test_assertion_is_not_a_catch(self):
        self.assertFalse(
            consistent(
                "The test catches the error.",
                [excerpt("// catch (e) {}\nexpect(run).toThrow(Error)")],
            )
        )

    def test_exit_before_listener_with_overlapping_chunks(self):
        code = """if (job.closed) {
  return Promise.reject(new Error())
}
job.listener = () => {
  queue.remove(job)
}"""
        hits = [excerpt(code, 10), excerpt(code.split("\n", 1)[1], 11)]
        draft = [
            dict(text="It rejects the promise.", sources=[1]),
            dict(text="It removes the job from the queue.", sources=[2]),
        ]
        lines, refs = render(draft, hits, "What if the job is already closed?")
        self.assertEqual(lines, ["It rejects the promise. [1]"])
        self.assertEqual(refs, hits[:1])
        self.assertEqual(len(render(draft, hits, "What does the listener do?")[0]), 2)

    def test_negative_guard_does_not_prove_positive_exit(self):
        code = "if (!job.closed) {\n return false\n}\njob.listener = () => queue.remove(job)"
        lines, _ = render(
            [dict(text="It removes the job.", sources=[1])],
            [excerpt(code)],
            "What if already closed?",
        )
        self.assertTrue(lines)

    def test_malformed_items_do_not_discard_an_independent_answer(self):
        draft = [None, {}, dict(text=3), dict(text="It returns 4.", sources=[1])]
        self.assertEqual(render(draft, [excerpt("return 4")])[0], ["It returns 4. [1]"])
