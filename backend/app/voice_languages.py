"""Input languages and literal examples shared by the browser and command parser."""
from dataclasses import asdict, dataclass
from typing import Literal

InputLanguage = Literal[
    "en-IN", "hi-IN", "ta-IN", "te-IN", "bn-IN", "mr-IN", "gu-IN",
    "kn-IN", "ml-IN", "pa-IN", "ur-IN",
]


@dataclass(frozen=True)
class Guide:
    label: str
    job: str
    correction: str
    payment: str
    confirm: str
    cancel: str
    repeat: str
    dues: str


GUIDES = {
    "en-IN": Guide("English", "I repaired Meena’s fan. The bill was 500 rupees. She paid 200 in cash.",
        "The bill is {amount}", "I received {amount} in cash", "Confirm and save", "Cancel it", "Repeat that", "Who owes me money"),
    "hi-IN": Guide("हिन्दी · Hindi", "मैंने मीना का पंखा ठीक किया। बिल 500 रुपये था। 200 रुपये नकद मिले।",
        "बिल {amount} रुपये है", "{amount} रुपये नकद मिले", "पुष्टि करके सेव करो", "रद्द करो", "फिर से बोलो", "किससे पैसे लेने हैं"),
    "ta-IN": Guide("தமிழ் · Tamil", "மீனாவின் மின்விசிறியைச் சரி செய்தேன். பில் 500 ரூபாய். 200 ரூபாய் ரொக்கமாகக் கிடைத்தது.",
        "பில் {amount} ரூபாய்", "{amount} ரூபாய் ரொக்கமாகக் கிடைத்தது", "உறுதி செய்து சேமி", "ரத்து செய்", "மீண்டும் சொல்லு", "யாரிடம் பணம் வசூலிக்க வேண்டும்"),
    "te-IN": Guide("తెలుగు · Telugu", "మీనా ఫ్యాన్ బాగు చేశాను. బిల్లు 500 రూపాయలు. నగదుగా 200 రూపాయలు అందాయి.",
        "బిల్లు {amount} రూపాయలు", "నగదుగా {amount} రూపాయలు అందాయి", "నిర్ధారించి సేవ్ చేయి", "రద్దు చేయి", "మళ్లీ చెప్పు", "ఎవరి దగ్గర డబ్బు వసూలు చేయాలి"),
    "bn-IN": Guide("বাংলা · Bengali", "মীনার পাখা সারিয়েছি। বিল ৫০০ টাকা। নগদ ২০০ টাকা পেয়েছি।",
        "বিল {amount} টাকা", "নগদ {amount} টাকা পেয়েছি", "নিশ্চিত করে সেভ করো", "বাতিল করো", "আবার বলো", "কার কাছে টাকা পাব"),
    "mr-IN": Guide("मराठी · Marathi", "मी मीनाचा पंखा दुरुस्त केला. बिल ५०० रुपये आहे. २०० रुपये रोख मिळाले.",
        "बिल {amount} रुपये आहे", "{amount} रुपये रोख मिळाले", "खात्री करून सेव्ह करा", "रद्द करा", "पुन्हा सांगा", "कोणाकडून पैसे येणे आहेत"),
    "gu-IN": Guide("ગુજરાતી · Gujarati", "મેં મીનાનો પંખો રિપેર કર્યો. બિલ ૫૦૦ રૂપિયા થયું. ૨૦૦ રૂપિયા રોકડા મળ્યા.",
        "બિલ {amount} રૂપિયા છે", "{amount} રૂપિયા રોકડા મળ્યા", "ખાતરી કરીને સેવ કરો", "રદ કરો", "ફરી કહો", "કોની પાસેથી પૈસા લેવાના છે"),
    "kn-IN": Guide("ಕನ್ನಡ · Kannada", "ಮೀನಾಳ ಫ್ಯಾನ್ ಸರಿಪಡಿಸಿದೆ. ಬಿಲ್ 500 ರೂಪಾಯಿ. 200 ರೂಪಾಯಿ ನಗದು ಸಿಕ್ಕಿತು.",
        "ಬಿಲ್ {amount} ರೂಪಾಯಿ", "{amount} ರೂಪಾಯಿ ನಗದು ಸಿಕ್ಕಿತು", "ಖಚಿತಪಡಿಸಿ ಉಳಿಸಿ", "ರದ್ದು ಮಾಡಿ", "ಮತ್ತೆ ಹೇಳಿ", "ಯಾರಿಂದ ಹಣ ಬರಬೇಕು"),
    "ml-IN": Guide("മലയാളം · Malayalam", "മീനയുടെ ഫാൻ നന്നാക്കി. ബിൽ 500 രൂപയാണ്. 200 രൂപ പണമായി കിട്ടി.",
        "ബിൽ {amount} രൂപയാണ്", "{amount} രൂപ പണമായി കിട്ടി", "ഉറപ്പാക്കി സേവ് ചെയ്യൂ", "റദ്ദാക്കൂ", "വീണ്ടും പറയൂ", "ആരിൽ നിന്ന് പണം കിട്ടാനുണ്ട്"),
    "pa-IN": Guide("ਪੰਜਾਬੀ · Punjabi", "ਮੈਂ ਮੀਨਾ ਦਾ ਪੱਖਾ ਠੀਕ ਕੀਤਾ। ਬਿੱਲ 500 ਰੁਪਏ ਸੀ। 200 ਰੁਪਏ ਨਕਦ ਮਿਲੇ।",
        "ਬਿੱਲ {amount} ਰੁਪਏ ਹੈ", "{amount} ਰੁਪਏ ਨਕਦ ਮਿਲੇ", "ਪੁਸ਼ਟੀ ਕਰਕੇ ਸੇਵ ਕਰੋ", "ਰੱਦ ਕਰੋ", "ਫਿਰ ਦੱਸੋ", "ਕਿਸ ਤੋਂ ਪੈਸੇ ਲੈਣੇ ਹਨ"),
    "ur-IN": Guide("اردو · Urdu", "میں نے مینا کا پنکھا ٹھیک کیا۔ بل ۵۰۰ روپے تھا۔ ۲۰۰ روپے نقد ملے۔",
        "بل {amount} روپے ہے", "{amount} روپے نقد ملے", "تصدیق کر کے محفوظ کریں", "منسوخ کریں", "دوبارہ بتائیں", "کس سے پیسے لینے ہیں"),
}


def language_options():
    options = {}
    for code, guide in GUIDES.items():
        options[code] = {**asdict(guide), "correction": guide.correction.format(amount=600),
                         "payment": guide.payment.format(amount=300)}
    return options


def reply_language(language):
    # The domain currently composes its questions and summaries in these two languages.
    return "ta-IN" if language == "ta-IN" else "en-IN"

