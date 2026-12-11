from paginate import page

ITEMS = list(range(10))


def test_first_page():
    assert page(ITEMS, 1, 3) == [0, 1, 2]


def test_second_page():
    assert page(ITEMS, 2, 3) == [3, 4, 5]


def test_last_partial():
    assert page(ITEMS, 4, 3) == [9]
