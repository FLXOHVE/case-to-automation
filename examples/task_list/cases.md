# Synthetic task list

This is the reviewed example shipped with [Evidence Test Workbench](https://github.com/FLXOHVE/evidence-test-workbench). [handoff.json](handoff.json) contains the upstream draft and source excerpts. [review.json](review.json) binds this specific version to independently written [unittest methods](run_tests.py).

Start every test with active tasks A and B and completed task C.

| Case ID | Observation | Native method |
|---|---|---|
| TASK-051590dad33a5342 | All shows exactly A, B and C | test_all |
| TASK-64bad294e69bbc5a | Active shows exactly A and B | test_active |
| TASK-a1ce38bdd370a122 | Completed shows exactly C | test_completed |
| TASK-e62daab2a5e6f8a8 | Complete A, observe it as completed, then archive it. Verify both presence in the archive and absence from the default list. | test_complete_and_archive |

External synchronization (`O-SYNC`) has no specified outcome. It remains deferred in every run. The separate skip scenario simulates an unavailable prerequisite for the archive test.

The review flag applies only to this synthetic example. The upstream draft remains unapproved. Re-check the assertions and deferred scope whenever its content changes.
