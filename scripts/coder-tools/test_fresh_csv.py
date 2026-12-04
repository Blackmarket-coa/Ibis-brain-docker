import copy
import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest

import csv_task as task
import csv_verifier as verifier
from reservation_verifier import Protocol
from test_reservation_benchmark import response


def run_trusted(files, data):
 with tempfile.TemporaryDirectory() as tmp:
  for name, text in files.items(): (Path(tmp) / name).write_text(text)
  worker = Path(__file__).parent / 'csv-benchmark/worker.mjs'
  process = sp.Popen(['node', '--experimental-vm-modules', str(worker), tmp], stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, bufsize=0)
  try:
   result = verifier.Verifier(Protocol(process), data).run()
   process.stdin.close(); process.stdin = None; process.wait(timeout=5)
   result['runtime_exit'] = process.returncode
   if process.returncode != 0: raise AssertionError('Trusted fixture runtime did not exit cleanly')
   return result
  finally:
   if process.poll() is None: process.kill()
   process.communicate(timeout=5)


def host_report(passed):
 return {'passed': passed, 'assertions': 5, 'runtime_exit': 0,
         'groups': [{'name': n, 'passed': passed, **({} if passed else {'witness': {'secret_case': 'HIDDEN_CASE'}, 'error': 'HIDDEN_CASE'})} for n in task.VIOLATIONS]}


def review(files, disposition='approve'):
 return response({'disposition': disposition, 'quote': files['keys.mjs'].splitlines()[0],
                  'comment': 'Source-grounded fixture review only.', 'limitations': 'Same model; no test access.'})


class OracleTests(unittest.TestCase):
 def test_reference_and_frozen_fresh_arrays_pass_both_independent_splits(self):
  dev, held = verifier.independent_bundles(60593719, 90817643)
  frozen = dict(task.REFERENCE); frozen['keys.mjs'] = frozen['keys.mjs'].replace('return fields;', 'return Object.freeze(fields);')
  for source in (task.REFERENCE, frozen):
   for data in (dev, held):
    with self.subTest(frozen=source is frozen, split=data['split']): self.assertTrue(task.validate_report(run_trusted(source, data)))

 def test_generated_roundtrips_agree_with_python_reader_and_have_no_cross_split_overlap(self):
  dev, held = verifier.independent_bundles(1, 2)
  self.assertEqual(len(verifier.input_ids(dev)), 80); self.assertFalse(verifier.input_ids(dev) & verifier.input_ids(held))
  for data in (dev, held):
   for case in data['generated']: self.assertEqual(verifier.oracle(case['text'], case['delimiter']), case['fields'])
  self.assertEqual(verifier.oracle(''), []); self.assertEqual(verifier.oracle('""'), [''])
  self.assertEqual(verifier.oracle('"a\r\nb",'), ['a\r\nb', ''])

 def test_baseline_and_lossy_mutations_are_rejected(self):
  data = verifier.bundle(33317, 'dev')
  variants = [task.BASELINE]
  original = task.REFERENCE['keys.mjs']
  changes = [original.replace('return fields;', 'return fields.map(value => value.trim());'),
             original.replace('return fields;', "return fields.map(value => value.normalize('NFC'));"),
             original.replace('return [];', "return [''];"),
             original.replace('!validDelimiter(delimiter)', 'false'),
             original.replace("if (character !== delimiter) throw new Error('garbage after quote');", "if (false) throw new Error('garbage after quote');")]
  changes.append('const cache = new Map();\n' + original.replace("  if (text.length === 0)", "  const cacheKey = JSON.stringify([text, delimiter]);\n  if (cache.has(cacheKey)) return cache.get(cacheKey);\n  if (text.length === 0)").replace('return fields;', 'cache.set(cacheKey, fields); return fields;'))
  variants += [{**task.REFERENCE, 'keys.mjs': text} for text in changes]
  for source in variants:
   with self.subTest(source=source['keys.mjs'][-160:]): self.assertFalse(task.validate_report(run_trusted(source, data)))

 def test_report_and_feedback_require_complete_typed_evidence_and_exclude_test_material(self):
  report = host_report(False); feedback = task.feedback(report)
  self.assertNotIn('HIDDEN_CASE', json.dumps(feedback)); self.assertNotIn('witness', json.dumps(feedback))
  for key, value in (('runtime_exit', True), ('groups', []), ('assertions', 0), ('passed', True)):
   bad = copy.deepcopy(report); bad[key] = value
   with self.assertRaises(ValueError): task.feedback(bad)


class WorkflowTests(unittest.TestCase):
 def exercise(self, *, first_bad=False, second_bad=False, held_bad=False, rejection=False):
  evidence = {}; authors = []; checks = []; reviews = []
  def author(number, message, before):
   authors.append((number, message)); files = dict(before)
   files['keys.mjs'] = task.REFERENCE['keys.mjs'] + ('\n' * number if (number == 1 and first_bad) or (number == 2 and second_bad) else '')
   return files, {'fixture': True}
  def verify(label, files, data):
   checks.append(label)
   passed = not ((label == 'candidate-1' and first_bad) or (label == 'candidate-2' and second_bad) or (label == 'holdout' and held_bad))
   return host_report(passed)
  def reviewer(files):
   reviews.append(task.review_messages(files)); return review(files, 'needs_changes' if rejection else 'approve')
  task.workflow(author, verify, reviewer, {'secret_seed': 998178293}, {'secret_seed': 771089322}, evidence)
  return evidence, authors, checks, reviews

 def test_first_attempt_and_feedback_repair_are_recorded_separately(self):
  first, authors, checks, reviews = self.exercise()
  self.assertTrue(first['passed']); self.assertTrue(first['first_attempt_development_passed']); self.assertFalse(first['repair_used'])
  self.assertEqual((len(authors), len(reviews)), (1, 1)); self.assertEqual(checks, ['candidate-1', 'holdout'])
  repaired, authors, checks, reviews = self.exercise(first_bad=True)
  self.assertTrue(repaired['passed']); self.assertFalse(repaired['first_attempt_development_passed']); self.assertTrue(repaired['repair_used'])
  self.assertEqual((len(authors), len(reviews)), (2, 1)); self.assertEqual(checks, ['candidate-1', 'candidate-2', 'holdout'])
  self.assertNotIn('HIDDEN_CASE', authors[1][1]); self.assertNotIn('998178293', authors[1][1])
  self.assertNotIn('development_failures', json.dumps(reviews)); self.assertNotIn('secret_seed', json.dumps(reviews))

 def test_holdout_failure_or_review_approval_cannot_trigger_more_repairs_or_override_failed_tests(self):
  held, authors, checks, reviews = self.exercise(held_bad=True)
  self.assertFalse(held['passed']); self.assertEqual(len(authors), 1); self.assertEqual(checks, ['candidate-1', 'holdout'])
  failed, authors, checks, reviews = self.exercise(first_bad=True, second_bad=True)
  self.assertFalse(failed['passed']); self.assertEqual(len(authors), 2); self.assertNotIn('holdout', checks)
  rejected, _, _, _ = self.exercise(rejection=True); self.assertFalse(rejected['passed'])

 def test_source_errors_cannot_be_retried_and_review_requires_real_source_quote(self):
  for kind in ('noop', 'outside', 'runtime-api'):
   events = []
   def author(number, message, before):
    events.append(number); files = dict(before)
    if kind != 'noop': files['keys.mjs'] = task.REFERENCE['keys.mjs']
    if kind == 'outside': files['inventory.mjs'] += '\n'
    if kind == 'runtime-api': files['keys.mjs'] = 'process.exit(0)'
    return files, {}
   with self.assertRaises(ValueError): task.workflow(author, lambda *a: self.fail('must not verify'), lambda *a: self.fail('must not review'), {}, {}, {})
   self.assertEqual(events, [1])
  good = review(task.REFERENCE); task.validate_review(good, task.REFERENCE)
  bad = review(task.REFERENCE); value = json.loads(bad['choices'][0]['message']['content']); value['quote'] = 'invented source'; bad = response(value)
  with self.assertRaises(ValueError): task.validate_review(bad, task.REFERENCE)
