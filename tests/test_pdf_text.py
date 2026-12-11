from pdf_text import real_text


def test_real_text_tells_unicode_and_english_from_old_fonts():
    assert real_text("विधान सभा प्रश्न। विभाग का नाम : उद्योग विभाग। प्रश्न संख्या तारांकित : 4982। मुख्य मंत्री बतलाने की कृपा करेंगे")
    assert real_text("Will the Chief Minister be pleased to state the details of the scheme in the district during the year")
    # Kruti Dev: the same Hindi in an old font gives Latin letters
    assert not real_text("fo/kku lHkk iz'u foHkkx dk uke m|ksx foHkkx iz'u la[;k rkjkafdr eq[;ea=h crykus dh d`ik djsaxs")
    assert not real_text("Digitally signed by")
