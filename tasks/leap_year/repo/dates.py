DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

def is_leap(year):
    return year % 4 == 0

def days_in_month(year, month):
    if month == 2 and is_leap(year):
        return 29
    return DAYS[month - 1]

def day_number(year, month, day):
    """Days since 0001-01-01."""
    n = 0
    for y in range(1, year):
        n += 366 if is_leap(y) else 365
    for m in range(1, month):
        n += days_in_month(year, m)
    return n + day - 1

def days_between(a, b):
    """a and b are (year, month, day). Result is positive when b is later."""
    return day_number(*b) - day_number(*a)
