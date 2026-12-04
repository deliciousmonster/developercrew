# Verify an issue (issue given)

1. Resolve it: read the tracker item without credentials, or take the description as the claim.
2. Clone, baseline and engineering intake as above, if the target has none yet.
3. Reproduce it on the default branch (`identify_and_reproduce`, Scout); a second agent confirms
   (`confirm_reproduction`, Reviewer). If it does not reproduce, report what ran and stop with a
   survey.
4. Check upstream branches and open PRs for work that already fixes it; if one does, report it and
   stop.
5. Report the verdict, the evidence and a recommendation, then continue under **Carry an issue** (`modes/carry-issue.md`)
   if the owner agrees.
