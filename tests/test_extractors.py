from app.services import bangla, extractors


def test_bangla_number_words():
    assert bangla.number_to_words(0) == "শূন্য"
    assert bangla.number_to_words(57) == "সাতান্ন"
    assert bangla.number_to_words(500) == "পাঁচশো"
    assert bangla.number_to_words(1550) == "এক হাজার পাঁচশো পঞ্চাশ"
    assert bangla.number_to_words(250000) == "দুই লাখ পঞ্চাশ হাজার"
    assert bangla.taka(100) == "একশো টাকা"


def test_bangla_digits_round_trip():
    assert bangla.to_english_digits("০১৭১২৩৪৫৬৭৮") == "01712345678"
    assert bangla.to_bangla_digits(2026) == "২০২৬"


def test_mobile_numbers_in_many_formats():
    text = "Call 01712-345678 or +880 1812 345678, বিকাশ: ০১৯১২৩৪৫৬৭৮. Not 0123456789."
    nums = extractors.find_mobile_numbers(text)
    assert [n["number"] for n in nums] == ["01712345678", "01812345678", "01912345678"]
    assert [n["operator"] for n in nums] == ["Grameenphone", "Robi", "Banglalink"]
    assert nums[0]["formatted"] == "+880 1712-345678"


def test_mobile_numbers_deduplicated():
    assert len(extractors.find_mobile_numbers("01712345678 / 01712345678")) == 1


def test_passport_mrz_icao_specimen():
    text = "PASSPORT\nP<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C36UTO7408122F1204159ZE184226B<<<<<10"
    p = extractors.parse_document(text)
    assert p["document_type"] == "passport"
    assert p["surname"] == "ERIKSSON" and p["given_names"] == "ANNA MARIA"
    assert p["passport_number"] == "L898902C3"
    assert p["date_of_birth"] == "1974-08-12"
    assert p["expiry_date"] == "2012-04-15"
    assert p["sex"] == "Female"
    assert p["mrz_valid"] is True


def test_passport_mrz_detects_bad_check_digit():
    text = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C37UTO7408122F1204159ZE184226B<<<<<10"
    assert extractors.parse_passport(text)["mrz_checks"]["passport_number"] is False


def test_nid_smart_card():
    text = ("গণপ্রজাতন্ত্রী বাংলাদেশ সরকার\nNational ID Card / জাতীয় পরিচয় পত্র\nনাম: মুবাস সেরা নুন\n"
            "Name: MUBAS SERA NOON\nপিতা: আব্দুল করিম\nমাতা: রহিমা বেগম\nDate of Birth: 12 Mar 2002\nID NO: 123 456 7890")
    nid = extractors.parse_document(text)
    assert nid["document_type"] == "nid"
    assert nid["name_en"] == "MUBAS SERA NOON"
    assert nid["name_bn"] == "মুবাস সেরা নুন"
    assert nid["date_of_birth"] == "2002-03-12"
    assert nid["nid_number"] == "1234567890"
    assert nid["nid_format"] == "smart card"


def test_bkash_receipt():
    text = ("bKash\nSend Money\nTo: 01812345678\nAmount: Tk 1,500.00\nFee: Tk 0.00\n"
            "TrxID: BGH4K2L9QZ\nBalance: Tk 3,215.50\n09/12/2026 10:42 AM")
    r = extractors.parse_document(text)
    assert r["provider"] == "bKash"
    assert r["transaction_id"] == "BGH4K2L9QZ"
    assert r["amount"] == 1500.0 and r["fee"] == 0.0 and r["balance"] == 3215.5
    assert r["date"] == "2026-12-09"
    assert r["counterparty"] == "01812345678"


def test_dates():
    assert extractors.parse_date("১২-০৩-২০০২") == "2002-03-12"
    assert extractors.parse_date("2025-11-01") == "2025-11-01"
    assert extractors.parse_date("no date") is None
