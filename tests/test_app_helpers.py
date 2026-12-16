from desk.web import normalise_phone


def test_phone_formats_are_normalised():
    assert normalise_phone("03000000102") == "0300-0000102"
    assert normalise_phone("0300 0000102") == "0300-0000102"
    assert normalise_phone("0300-0000102") == "0300-0000102"


def test_bad_phone_is_rejected_without_lookup():
    assert normalise_phone("hello") is None
    assert normalise_phone("0300") is None
