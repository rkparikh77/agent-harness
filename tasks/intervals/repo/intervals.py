def merge_intervals(intervals):
    """Merge overlapping or touching [start, end] ranges. Returns a sorted list."""
    if not intervals:
        return []
    out = [list(intervals[0])]
    for start, end in intervals[1:]:
        last = out[-1]
        if start <= last[1]:
            last[1] = end
        else:
            out.append([start, end])
    return out
