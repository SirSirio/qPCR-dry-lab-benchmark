"""The choices for which the original and ours are compared: name -> what differs from the defaults of the original."""

NO_LADDERS = {"use_ladder_1": False, "use_ladder_2": False}
NONE_ON = {name: False for name in ("ladder_1_left", "ladder_1_right", "ladder_2_left", "ladder_2_right", "ladder_1_left_gel2",
                                    "ladder_1_right_gel2", "ladder_2_left_gel2", "ladder_2_right_gel2")}
ONLY_LADDERS = {"num_PCR_strips": 1, "Loading_Buffer": False, "use_ladder_1": True, "use_ladder_2": True, **NONE_ON}

CASES = {
    # how many strips, with and without loading buffer
    **{f"{n}-strips-{'with' if buffer else 'no'}-buffer": {"num_PCR_strips": n, "Loading_Buffer": buffer}
       for n in (1, 2, 3, 5, 6, 7, 9, 12, 13, 18) for buffer in (True, False)},
    # each switch of the ladders alone, then the two ladders side by side, crossed, and switched off
    **{f"only-{name}": {**ONLY_LADDERS, name: True} for name in NONE_ON},
    "ladder-1-off": {"num_PCR_strips": 1, "use_ladder_1": False},
    "ladder-2-on-but-nowhere": {"num_PCR_strips": 1, "use_ladder_2": True},
    "ladders-1-left-2-right": {"num_PCR_strips": 6, "use_ladder_2": True, "ladder_1_right": False, "ladder_2_right": True,
                               "ladder_1_right_gel2": False, "ladder_2_right_gel2": True},
    "no-ladders": {"num_PCR_strips": 6, **NO_LADDERS},
    # choices that the original refuses: how far does it come?
    "both-ladders-left-gel-1": {"num_PCR_strips": 1, "ladder_2_left": True},
    "both-ladders-right-gel-2": {"num_PCR_strips": 1, "ladder_2_right_gel2": True},
    # the tips of the single lane
    "tips-5-left": {"num_PCR_strips": 2, "single_lane_remaining_tips": 5},
    "tips-4-left": {"num_PCR_strips": 2, "single_lane_remaining_tips": 4},
    "tips-1-left": {"num_PCR_strips": 2, "single_lane_remaining_tips": 1},
    "tips-0-left": {"num_PCR_strips": 2, "single_lane_remaining_tips": 0},
    "tips-0-left-none-needed": {"num_PCR_strips": 2, "single_lane_remaining_tips": 0, "Loading_Buffer": False, **NO_LADDERS},
    "single-lane-11": {"num_PCR_strips": 2, "single_lane_column": 11},
    "single-lane-1": {"num_PCR_strips": 2, "single_lane_column": 1, "single_lane_remaining_tips": 6},
    # a trace of loading buffer stays in the tip with each well: the tip is too full only at a later one
    "buffer-stops-at-well-6": {"num_PCR_strips": 5, "sample_volume": 17.9},
    "buffer-stops-at-well-7": {"num_PCR_strips": 6, "sample_volume": 14.9},
    "buffer-stops-at-well-2": {"num_PCR_strips": 7, "sample_volume": 12.8},
    "buffer-stops-at-well-8": {"num_PCR_strips": 11, "sample_volume": 8.1},
    "buffer-just-fits": {"num_PCR_strips": 11, "sample_volume": 8.0},
    # volumes at the ends
    "volume-1": {"num_PCR_strips": 3, "sample_volume": 1.0},
    "volume-2.5": {"num_PCR_strips": 6, "sample_volume": 2.5},
    "volume-10": {"num_PCR_strips": 6, "sample_volume": 10.0},
    "volume-10-9-strips": {"num_PCR_strips": 9, "sample_volume": 10.0},
    "volume-10-no-buffer": {"num_PCR_strips": 6, "sample_volume": 10.0, "Loading_Buffer": False},
    "volume-18.9": {"num_PCR_strips": 3, "sample_volume": 18.9},
    "volume-19": {"num_PCR_strips": 3, "sample_volume": 19.0},
    "volume-19-no-buffer": {"num_PCR_strips": 3, "sample_volume": 19.0, "Loading_Buffer": False},
    "volume-20": {"num_PCR_strips": 3, "sample_volume": 20.0},
    "volume-20-no-buffer": {"num_PCR_strips": 1, "sample_volume": 20.0, "Loading_Buffer": False},
}
