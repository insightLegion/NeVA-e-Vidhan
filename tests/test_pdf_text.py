from pdf_text import real_text


def test_real_text_tells_unicode_and_english_from_old_fonts():
    assert real_text("विधान सभा प्रश्न। विभाग का नाम : उद्योग विभाग। प्रश्न संख्या तारांकित : 4982। मुख्य मंत्री बतलाने की कृपा करेंगे")
    assert real_text("Will the Chief Minister be pleased to state the details of the scheme in the district during the year")
    # Kruti Dev: the same Hindi in an old font gives Latin letters
    assert not real_text("fo/kku lHkk iz'u foHkkx dk uke m|ksx foHkkx iz'u la[;k rkjkafdr eq[;ea=h crykus dh d`ik djsaxs")
    assert not real_text("Digitally signed by")


def test_fix_removes_the_marks_of_a_broken_font_map():
    from pdf_text import fix
    assert fix("பே" + chr(0xFFFD) + "ரவைைத் தலைைவர்") == "பேரவைத் தலைவர்"     # Tamil Nadu debates, 2026


def test_drawing_order_finds_vowel_signs_before_their_consonant():
    from pdf_text import drawing_order
    assert drawing_order("কিৰব িবচািৰেছা দুেয়াটা িবষয়েত সদস েকইগৰাকীৰ পৰা িবষয় কইটা সভা")    # Assam debate, 2026
    assert not drawing_order("বিচাৰিছো দুয়োটা বিষয়ত সদস্য কেইগৰাকীৰ পৰা বিষয় কেইটা সভা")
