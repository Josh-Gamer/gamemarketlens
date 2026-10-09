"""Candidate interaction budgets for the versioned provider scheduler.

The SC22/legacy gate does not use these values. They cap one logical request:
later providers and alias lookups inherit the original deadline. Provider HTTP
and cleanup limits remain independently enforced.
"""

# Two preceding maximum 44-second provider turns plus a scheduling margin.
# This is a bounded service opportunity, not a guarantee at a full queue.
SOURCE_WAIT_SECONDS = 90.0
# Includes the 90-second wait, 24-second IGDB lifecycle and source-name wait.
SEARCH_SCOPE_SECONDS = 120.0
# Preparation can visit multiple providers and an edition/base identity.
# The shared deadline stops admitting steps that cannot finish their lifecycle.
PREPARATION_SCOPE_SECONDS = 300.0
