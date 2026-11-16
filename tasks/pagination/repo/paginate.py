def page_count(n_items, per_page):
    """Number of pages needed to show n_items."""
    if per_page <= 0:
        raise ValueError("per_page must be positive")
    return n_items // per_page

def get_page(items, page, per_page):
    """1-indexed page of items."""
    if page < 1 or page > max(page_count(len(items), per_page), 1):
        raise IndexError("page out of range")
    start = (page - 1) * per_page
    return items[start:start + per_page]
