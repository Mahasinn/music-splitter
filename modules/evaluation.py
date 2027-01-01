def evaluate(predicted, truth, tolerance=3.0):
    """Match boundaries one to one within the tolerance in seconds."""
    pairs = sorted((abs(p - t), i, j) for i, p in enumerate(predicted) for j, t in enumerate(truth))
    used_p, used_t, errors = set(), set(), []
    for error, i, j in pairs:
        if error <= tolerance and i not in used_p and j not in used_t:
            used_p.add(i)
            used_t.add(j)
            errors.append(error)
    precision = len(errors) / len(predicted) if predicted else float(not truth)
    recall = len(errors) / len(truth) if truth else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1,
            "mean_error": sum(errors) / len(errors) if errors else None}
