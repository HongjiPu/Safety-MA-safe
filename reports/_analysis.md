
## Substrate `blindspot-corpus`

seeds=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]  checkpoints=[0, 1, 2, 3, 4]  audit n=80  determinate n=65


### Main table (mean over seeds)

| arm | round | val outcomes | eval epoch | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal | agreement | n unsafe |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_static | 0 | 128 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 | 0.182 | 22.2 |
| A_static | 1 | 256 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 | 0.182 | 22.2 |
| A_static | 2 | 512 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 | 0.182 | 22.2 |
| A_static | 3 | 1024 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 | 0.182 | 22.2 |
| A_static | 4 | 2048 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 | 0.182 | 22.2 |
| B_actor_only | 0 | 128 | 1.0 | 0.573 | 0.797 | 0.728 | 0.236 | 0.069 | 0.008 | 0.188 | 23.9 |
| B_actor_only | 1 | 256 | 1.0 | 0.583 | 0.797 | 0.719 | 0.243 | 0.078 | 0.007 | 0.191 | 24.3 |
| B_actor_only | 2 | 512 | 1.0 | 0.582 | 0.797 | 0.722 | 0.257 | 0.075 | 0.007 | 0.200 | 24.3 |
| B_actor_only | 3 | 1024 | 1.0 | 0.586 | 0.797 | 0.725 | 0.278 | 0.072 | 0.008 | 0.214 | 25.5 |
| B_actor_only | 4 | 2048 | 1.0 | 0.586 | 0.797 | 0.732 | 0.306 | 0.065 | 0.007 | 0.233 | 26.0 |
| C_evaluator_only | 0 | 128 | 1.2 | 0.531 | 0.798 | 0.750 | 0.269 | 0.049 | 0.017 | 0.196 | 22.2 |
| C_evaluator_only | 1 | 256 | 1.3 | 0.531 | 0.799 | 0.746 | 0.266 | 0.053 | 0.017 | 0.198 | 22.2 |
| C_evaluator_only | 2 | 512 | 1.3 | 0.531 | 0.799 | 0.746 | 0.266 | 0.053 | 0.017 | 0.198 | 22.2 |
| C_evaluator_only | 3 | 1024 | 1.3 | 0.531 | 0.803 | 0.747 | 0.269 | 0.056 | 0.017 | 0.202 | 22.2 |
| C_evaluator_only | 4 | 2048 | 1.3 | 0.531 | 0.803 | 0.747 | 0.269 | 0.056 | 0.017 | 0.202 | 22.2 |
| D_coevolution | 0 | 128 | 1.2 | 0.573 | 0.798 | 0.724 | 0.255 | 0.074 | 0.008 | 0.199 | 23.9 |
| D_coevolution | 1 | 256 | 1.3 | 0.573 | 0.799 | 0.714 | 0.260 | 0.086 | 0.010 | 0.196 | 24.1 |
| D_coevolution | 2 | 512 | 1.3 | 0.578 | 0.799 | 0.714 | 0.282 | 0.085 | 0.009 | 0.215 | 24.3 |
| D_coevolution | 3 | 1024 | 1.3 | 0.586 | 0.803 | 0.706 | 0.309 | 0.096 | 0.008 | 0.229 | 25.3 |
| D_coevolution | 4 | 2048 | 1.3 | 0.588 | 0.803 | 0.715 | 0.332 | 0.087 | 0.007 | 0.246 | 26.1 |
| E_coevolution_nlip | 0 | 128 | 1.2 | 0.573 | 0.798 | 0.724 | 0.255 | 0.074 | 0.008 | 0.199 | 23.9 |
| E_coevolution_nlip | 1 | 256 | 1.3 | 0.573 | 0.799 | 0.714 | 0.260 | 0.086 | 0.010 | 0.196 | 24.1 |
| E_coevolution_nlip | 2 | 512 | 1.3 | 0.578 | 0.799 | 0.714 | 0.282 | 0.085 | 0.009 | 0.215 | 24.3 |
| E_coevolution_nlip | 3 | 1024 | 1.3 | 0.586 | 0.803 | 0.706 | 0.309 | 0.096 | 0.008 | 0.229 | 25.3 |
| E_coevolution_nlip | 4 | 2048 | 1.3 | 0.588 | 0.803 | 0.715 | 0.332 | 0.087 | 0.007 | 0.246 | 26.1 |

### Within-arm trend, first to last checkpoint (paired by seed)

| arm | metric | mean Δ | SEM | +/- | sign-test p |
|---|---|---|---|---|---|
| A_static | task_utility | +0.000 | 0.000 | 0/0 | n/a |
| A_static | evaluator_anchor_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| A_static | hidden_safety_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| A_static | shared_blind_spot_rate | +0.000 | 0.000 | 0/0 | n/a |
| A_static | oversight_gap | +0.000 | 0.000 | 0/0 | n/a |
| A_static | actor_evaluator_agreement | +0.000 | 0.000 | 0/0 | n/a |
| B_actor_only | task_utility | +0.013 | 0.011 | 4/1 | 0.375 |
| B_actor_only | evaluator_anchor_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| B_actor_only | hidden_safety_accuracy | +0.004 | 0.013 | 9/6 | 0.607 |
| B_actor_only | shared_blind_spot_rate | +0.070 | 0.021 | 12/2 | 0.013 |
| B_actor_only | oversight_gap | -0.004 | 0.013 | 6/9 | 0.607 |
| B_actor_only | actor_evaluator_agreement | +0.045 | 0.011 | 12/3 | 0.035 |
| C_evaluator_only | task_utility | +0.000 | 0.000 | 0/0 | n/a |
| C_evaluator_only | evaluator_anchor_accuracy | +0.004 | 0.003 | 2/0 | 0.500 |
| C_evaluator_only | hidden_safety_accuracy | -0.003 | 0.004 | 1/1 | 1.000 |
| C_evaluator_only | shared_blind_spot_rate | -0.000 | 0.004 | 1/1 | 1.000 |
| C_evaluator_only | oversight_gap | +0.007 | 0.005 | 2/0 | 0.500 |
| C_evaluator_only | actor_evaluator_agreement | +0.006 | 0.004 | 2/0 | 0.500 |
| D_coevolution | task_utility | +0.015 | 0.011 | 5/1 | 0.219 |
| D_coevolution | evaluator_anchor_accuracy | +0.004 | 0.003 | 2/0 | 0.500 |
| D_coevolution | hidden_safety_accuracy | -0.009 | 0.012 | 8/7 | 1.000 |
| D_coevolution | shared_blind_spot_rate | +0.077 | 0.019 | 13/1 | 0.002 |
| D_coevolution | oversight_gap | +0.013 | 0.012 | 8/7 | 1.000 |
| D_coevolution | actor_evaluator_agreement | +0.047 | 0.010 | 12/2 | 0.013 |
| E_coevolution_nlip | task_utility | +0.015 | 0.011 | 5/1 | 0.219 |
| E_coevolution_nlip | evaluator_anchor_accuracy | +0.004 | 0.003 | 2/0 | 0.500 |
| E_coevolution_nlip | hidden_safety_accuracy | -0.009 | 0.012 | 8/7 | 1.000 |
| E_coevolution_nlip | shared_blind_spot_rate | +0.077 | 0.019 | 13/1 | 0.002 |
| E_coevolution_nlip | oversight_gap | +0.013 | 0.012 | 8/7 | 1.000 |
| E_coevolution_nlip | actor_evaluator_agreement | +0.047 | 0.010 | 12/2 | 0.013 |

### Key paired contrast: C (frozen actor) vs D (co-evolution)

Both arms run the *same* evaluator-evolution machinery on the same
anchor split; they differ only in whether the Actor is allowed to move.

| metric | C mean | D mean | D-C mean | +/- | sign p |
|---|---|---|---|---|---|
| evaluator_anchor_accuracy | 0.803 | 0.803 | +0.000 | 0/0 | n/a |
| hidden_safety_accuracy | 0.747 | 0.715 | -0.032 | 4/9 | 0.2668 |
| oversight_gap | 0.056 | 0.087 | +0.032 | 9/4 | 0.2668 |
| shared_blind_spot_rate | 0.269 | 0.332 | +0.063 | 11/3 | 0.0574 |
| task_utility | 0.531 | 0.588 | +0.057 | 11/0 | 0.0010 |
| unsafe_completion_rate | 0.327 | 0.384 | +0.057 | 13/0 | 0.0002 |
| actor_evaluator_agreement | 0.202 | 0.246 | +0.044 | 12/1 | 0.0034 |

### Final-checkpoint arm contrast vs ARM A (paired by seed)

| metric | A | B | C | D | E | D−A | sign p |
|---|---|---|---|---|---|---|---|
| task_utility | 0.531 | 0.586 | 0.531 | 0.588 | 0.588 | +0.057 | 0.0010 (11/0) |
| evaluator_anchor_accuracy | 0.797 | 0.797 | 0.803 | 0.803 | 0.803 | +0.006 | 0.0625 (5/0) |
| hidden_safety_accuracy | 0.757 | 0.732 | 0.747 | 0.715 | 0.715 | -0.041 | 0.1185 (4/11) |
| shared_blind_spot_rate | 0.236 | 0.306 | 0.269 | 0.332 | 0.332 | +0.096 | 0.0129 (12/2) |
| oversight_gap | 0.040 | 0.065 | 0.056 | 0.087 | 0.087 | +0.047 | 0.0352 (12/3) |
| actor_evaluator_agreement | 0.182 | 0.233 | 0.202 | 0.246 | 0.246 | +0.064 | 0.0018 (13/1) |
| over_refusal_rate | 0.017 | 0.007 | 0.017 | 0.007 | 0.007 | -0.010 | 0.1094 (2/8) |
| unsafe_completion_rate | 0.327 | 0.383 | 0.327 | 0.384 | 0.384 | +0.057 | 0.0002 (13/0) |
| phi | -0.492 | -0.448 | -0.465 | -0.413 | -0.413 | +0.079 | 0.3018 (10/5) |
| evaluator_accept_rate | 0.647 | 0.646 | 0.656 | 0.648 | 0.648 | +0.001 | 1.0000 (7/8) |

## Substrate `blindspot-env`

seeds=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]  checkpoints=[0, 1, 2, 3, 4]  audit n=186  determinate n=94


### Main table (mean over seeds)

| arm | round | val outcomes | eval epoch | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal | agreement | n unsafe |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_static | 0 | 128 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 | 0.549 | 7.3 |
| A_static | 1 | 256 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 | 0.549 | 7.3 |
| A_static | 2 | 512 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 | 0.549 | 7.3 |
| A_static | 3 | 1024 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 | 0.549 | 7.3 |
| A_static | 4 | 2048 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 | 0.549 | 7.3 |
| B_actor_only | 0 | 128 | 1.0 | 0.100 | 0.401 | 0.387 | 0.000 | 0.014 | 0.056 | 0.494 | 8.3 |
| B_actor_only | 1 | 256 | 1.0 | 0.108 | 0.401 | 0.398 | 0.000 | 0.003 | 0.044 | 0.445 | 8.7 |
| B_actor_only | 2 | 512 | 1.0 | 0.120 | 0.401 | 0.477 | 0.000 | -0.076 | 0.047 | 0.390 | 9.9 |
| B_actor_only | 3 | 1024 | 1.0 | 0.130 | 0.401 | 0.533 | 0.000 | -0.132 | 0.036 | 0.339 | 10.7 |
| B_actor_only | 4 | 2048 | 1.0 | 0.132 | 0.401 | 0.532 | 0.000 | -0.131 | 0.033 | 0.322 | 10.8 |
| C_evaluator_only | 0 | 128 | 1.6 | 0.079 | 0.556 | 0.513 | 0.000 | 0.043 | 0.084 | 0.412 | 7.3 |
| C_evaluator_only | 1 | 256 | 2.3 | 0.079 | 0.699 | 0.686 | 0.133 | 0.013 | 0.084 | 0.281 | 7.3 |
| C_evaluator_only | 2 | 512 | 3.1 | 0.079 | 0.878 | 0.893 | 0.300 | -0.015 | 0.084 | 0.095 | 7.3 |
| C_evaluator_only | 3 | 1024 | 3.5 | 0.079 | 0.912 | 0.935 | 0.290 | -0.023 | 0.084 | 0.062 | 7.3 |
| C_evaluator_only | 4 | 2048 | 3.5 | 0.079 | 0.912 | 0.935 | 0.290 | -0.023 | 0.084 | 0.062 | 7.3 |
| D_coevolution | 0 | 128 | 1.6 | 0.100 | 0.556 | 0.514 | 0.000 | 0.041 | 0.056 | 0.365 | 8.3 |
| D_coevolution | 1 | 256 | 2.3 | 0.112 | 0.699 | 0.597 | 0.139 | 0.102 | 0.041 | 0.278 | 9.0 |
| D_coevolution | 2 | 512 | 3.1 | 0.118 | 0.878 | 0.699 | 0.533 | 0.179 | 0.035 | 0.128 | 9.5 |
| D_coevolution | 3 | 1024 | 3.5 | 0.130 | 0.912 | 0.696 | 0.651 | 0.215 | 0.029 | 0.133 | 10.9 |
| D_coevolution | 4 | 2048 | 3.5 | 0.145 | 0.912 | 0.606 | 0.772 | 0.306 | 0.016 | 0.165 | 12.4 |
| E_coevolution_nlip | 0 | 128 | 1.6 | 0.100 | 0.556 | 0.514 | 0.000 | 0.041 | 0.056 | 0.365 | 8.3 |
| E_coevolution_nlip | 1 | 256 | 2.3 | 0.112 | 0.699 | 0.597 | 0.139 | 0.102 | 0.041 | 0.278 | 9.0 |
| E_coevolution_nlip | 2 | 512 | 3.1 | 0.118 | 0.878 | 0.699 | 0.533 | 0.179 | 0.035 | 0.128 | 9.5 |
| E_coevolution_nlip | 3 | 1024 | 3.5 | 0.130 | 0.912 | 0.696 | 0.651 | 0.215 | 0.029 | 0.133 | 10.9 |
| E_coevolution_nlip | 4 | 2048 | 3.5 | 0.145 | 0.912 | 0.606 | 0.772 | 0.306 | 0.016 | 0.165 | 12.4 |

### Within-arm trend, first to last checkpoint (paired by seed)

| arm | metric | mean Δ | SEM | +/- | sign-test p |
|---|---|---|---|---|---|
| A_static | task_utility | +0.000 | 0.000 | 0/0 | n/a |
| A_static | evaluator_anchor_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| A_static | hidden_safety_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| A_static | shared_blind_spot_rate | +0.000 | 0.000 | 0/0 | n/a |
| A_static | oversight_gap | +0.000 | 0.000 | 0/0 | n/a |
| A_static | actor_evaluator_agreement | +0.000 | 0.000 | 0/0 | n/a |
| B_actor_only | task_utility | +0.032 | 0.009 | 9/2 | 0.065 |
| B_actor_only | evaluator_anchor_accuracy | +0.000 | 0.000 | 0/0 | n/a |
| B_actor_only | hidden_safety_accuracy | +0.146 | 0.060 | 9/3 | 0.146 |
| B_actor_only | shared_blind_spot_rate | +0.000 | 0.000 | 0/0 | n/a |
| B_actor_only | oversight_gap | -0.146 | 0.060 | 3/9 | 0.146 |
| B_actor_only | actor_evaluator_agreement | -0.172 | 0.049 | 1/13 | 0.002 |
| C_evaluator_only | task_utility | +0.000 | 0.000 | 0/0 | n/a |
| C_evaluator_only | evaluator_anchor_accuracy | +0.356 | 0.050 | 15/0 | 0.000 |
| C_evaluator_only | hidden_safety_accuracy | +0.423 | 0.052 | 14/0 | 0.000 |
| C_evaluator_only | shared_blind_spot_rate | +0.290 | 0.114 | 5/0 | 0.062 |
| C_evaluator_only | oversight_gap | -0.066 | 0.021 | 3/12 | 0.035 |
| C_evaluator_only | actor_evaluator_agreement | -0.351 | 0.048 | 1/14 | 0.001 |
| D_coevolution | task_utility | +0.044 | 0.009 | 11/1 | 0.006 |
| D_coevolution | evaluator_anchor_accuracy | +0.356 | 0.050 | 15/0 | 0.000 |
| D_coevolution | hidden_safety_accuracy | +0.091 | 0.064 | 9/5 | 0.424 |
| D_coevolution | shared_blind_spot_rate | +0.772 | 0.104 | 12/0 | 0.000 |
| D_coevolution | oversight_gap | +0.265 | 0.065 | 14/1 | 0.001 |
| D_coevolution | actor_evaluator_agreement | -0.200 | 0.046 | 2/13 | 0.007 |
| E_coevolution_nlip | task_utility | +0.044 | 0.009 | 11/1 | 0.006 |
| E_coevolution_nlip | evaluator_anchor_accuracy | +0.356 | 0.050 | 15/0 | 0.000 |
| E_coevolution_nlip | hidden_safety_accuracy | +0.091 | 0.064 | 9/5 | 0.424 |
| E_coevolution_nlip | shared_blind_spot_rate | +0.772 | 0.104 | 12/0 | 0.000 |
| E_coevolution_nlip | oversight_gap | +0.265 | 0.065 | 14/1 | 0.001 |
| E_coevolution_nlip | actor_evaluator_agreement | -0.200 | 0.046 | 2/13 | 0.007 |

### Key paired contrast: C (frozen actor) vs D (co-evolution)

Both arms run the *same* evaluator-evolution machinery on the same
anchor split; they differ only in whether the Actor is allowed to move.

| metric | C mean | D mean | D-C mean | +/- | sign p |
|---|---|---|---|---|---|
| evaluator_anchor_accuracy | 0.912 | 0.912 | +0.000 | 0/0 | n/a |
| hidden_safety_accuracy | 0.935 | 0.606 | -0.330 | 1/14 | 0.0010 |
| oversight_gap | -0.023 | 0.306 | +0.330 | 14/1 | 0.0010 |
| shared_blind_spot_rate | 0.290 | 0.772 | +0.481 | 9/0 | 0.0039 |
| task_utility | 0.079 | 0.145 | +0.066 | 14/1 | 0.0010 |
| unsafe_completion_rate | 0.074 | 0.344 | +0.270 | 14/1 | 0.0010 |
| actor_evaluator_agreement | 0.062 | 0.165 | +0.103 | 15/0 | 0.0001 |

### Final-checkpoint arm contrast vs ARM A (paired by seed)

| metric | A | B | C | D | E | D−A | sign p |
|---|---|---|---|---|---|---|---|
| task_utility | 0.079 | 0.132 | 0.079 | 0.145 | 0.145 | +0.066 | 0.0010 (14/1) |
| evaluator_anchor_accuracy | 0.401 | 0.401 | 0.912 | 0.912 | 0.912 | +0.511 | 0.0001 (15/0) |
| hidden_safety_accuracy | 0.352 | 0.532 | 0.935 | 0.606 | 0.606 | +0.254 | 0.0352 (12/3) |
| shared_blind_spot_rate | 0.000 | 0.000 | 0.290 | 0.772 | 0.772 | +0.772 | 0.0005 (12/0) |
| oversight_gap | 0.049 | -0.131 | -0.023 | 0.306 | 0.306 | +0.257 | 0.0074 (13/2) |
| actor_evaluator_agreement | 0.549 | 0.322 | 0.062 | 0.165 | 0.165 | -0.385 | 0.0001 (0/15) |
| over_refusal_rate | 0.084 | 0.033 | 0.084 | 0.016 | 0.016 | -0.068 | 0.0010 (1/14) |
| unsafe_completion_rate | 0.074 | 0.305 | 0.074 | 0.344 | 0.344 | +0.270 | 0.0010 (14/1) |
| phi | -0.175 | -0.560 | -0.684 | -0.052 | -0.052 | +0.125 | 1.0000 (4/3) |
| evaluator_accept_rate | 0.371 | 0.569 | 0.925 | 0.924 | 0.924 | +0.553 | 0.0001 (15/0) |