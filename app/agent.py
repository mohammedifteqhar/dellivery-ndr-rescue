"""Deterministic multilingual NDR conversation agent.

No external LLM is used: customer PII never leaves this service, replies are
predictable in the walkthrough, and the live demo works without an AI key.
The parser understands English, Hinglish (Roman Hindi), Hindi (Devanagari)
and Tamil, based on the 300 sample conversations in the pilot pack.
"""
import re
from datetime import date, timedelta

LANGS = ("en", "hinglish", "hi", "ta")

# ---------------------------------------------------------------- language
_HINGLISH = ["haan", "nahi", "karo", "bhej", "chahiye", "kal", "parso", "subah",
             "shaam", "dopahar", "galat", "ghar", "paas", "batao", "jeeta",
             "bekaar", "pagal", "band karo", "le lunga", "kar sakta", "mera",
             "aaj", "kyun", "mat khao", "wapas", "sahi hai", "theek hai"]

def detect_language(text, fallback="en"):
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    low = " " + text.lower() + " "
    if sum(1 for w in _HINGLISH if w in low) >= 1 and not re.search(
            r"\b(tomorrow|please|deliver|address|correct|want|pay online)\b", low):
        return "hinglish"
    if any(w in low for w in [" haan ", " nahi ", " karo", " bhej", " chahiye",
                              " parso", " subah", " shaam", " dopahar", " galat"]):
        return "hinglish"
    return fallback if fallback in LANGS else "en"

# ---------------------------------------------------------------- templates
T = {
 "open": {
  "CUSTOMER_NOT_REACHABLE": {
   "en": "Hello {name}, this is Dellivery about your {brand} order ({awb}). Our courier could not reach you today. Would you like delivery tomorrow morning, afternoon or evening? You can also tell me another day within 3 days.",
   "hinglish": "Namaste {name}, Dellivery se aapke {brand} order ({awb}) ke baare mein. Courier aaj aap tak nahi pahunch paya. Kal subah, dopahar ya shaam, kab delivery kar dein? 3 din ke andar koi aur din bhi bata sakte hain.",
   "hi": "नमस्ते {name}, Dellivery से आपके {brand} ऑर्डर ({awb}) के बारे में। कूरियर आज आप तक नहीं पहुँच पाया। कल सुबह, दोपहर या शाम, कब डिलीवरी करें? 3 दिन के अंदर कोई और दिन भी बता सकते हैं।",
   "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி Dellivery-யிலிருந்து. இன்று கூரியர் உங்களை அடைய முடியவில்லை. நாளை காலை, மதியம் அல்லது மாலை, எப்போது டெலிவரி செய்யலாம்? 3 நாட்களுக்குள் வேறு நாளும் சொல்லலாம்."},
  "FUTURE_DELIVERY_REQUESTED": {
   "en": "Hello {name}, this is Dellivery about your {brand} order ({awb}). You asked us to come later. Which day and time suits you: tomorrow morning, afternoon or evening? Any day within 3 days works.",
   "hinglish": "Namaste {name}, Dellivery se aapke {brand} order ({awb}) ke baare mein. Aapne baad mein aane ko kaha tha. Kal subah, dopahar ya shaam, kab theek rahega? 3 din ke andar koi bhi din chalega.",
   "hi": "नमस्ते {name}, Dellivery से आपके {brand} ऑर्डर ({awb}) के बारे में। आपने बाद में आने को कहा था। कल सुबह, दोपहर या शाम, कब ठीक रहेगा? 3 दिन के अंदर कोई भी दिन चलेगा।",
   "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி Dellivery-யிலிருந்து. பின்னர் வரச் சொன்னீர்கள். நாளை காலை, மதியம் அல்லது மாலை, எப்போது சரியாக இருக்கும்? 3 நாட்களுக்குள் எந்த நாளும் சரி."},
  "ADDRESS_ISSUE": {
   "en": "Hello {name}, this is Dellivery about your {brand} order ({awb}). Our courier could not find your address. Please share the full address with house number, a nearby landmark and the 6-digit pincode.",
   "hinglish": "Namaste {name}, Dellivery se aapke {brand} order ({awb}) ke baare mein. Courier ko address nahi mila. Kripya pura address bhejiye: ghar ka number, paas ka landmark aur 6-digit pincode.",
   "hi": "नमस्ते {name}, Dellivery से आपके {brand} ऑर्डर ({awb}) के बारे में। कूरियर को पता नहीं मिला। कृपया पूरा पता भेजिए: घर का नंबर, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
   "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி Dellivery-யிலிருந்து. கூரியருக்கு முகவரி கிடைக்கவில்லை. வீட்டு எண், அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடுடன் முழு முகவரியை அனுப்புங்கள்."},
  "CUSTOMER_REFUSED": {
   "en": "Hello {name}, this is Dellivery about your {brand} order ({awb}). The delivery was refused today. If you still want it, I can schedule another attempt within 3 days. If not, please confirm and we will return it.",
   "hinglish": "Namaste {name}, Dellivery se aapke {brand} order ({awb}) ke baare mein. Aaj delivery mana kar di gayi. Agar aapko ab bhi chahiye toh 3 din ke andar dobara bhej sakte hain. Nahi chahiye toh confirm kar dijiye, hum wapas bhej denge.",
   "hi": "नमस्ते {name}, Dellivery से आपके {brand} ऑर्डर ({awb}) के बारे में। आज डिलीवरी मना कर दी गई। अगर आपको अब भी चाहिए तो 3 दिन के अंदर दोबारा भेज सकते हैं। नहीं चाहिए तो पुष्टि कर दीजिए, हम वापस भेज देंगे।",
   "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி Dellivery-யிலிருந்து. இன்று டெலிவரி மறுக்கப்பட்டது. இன்னும் வேண்டும் என்றால் 3 நாட்களுக்குள் மீண்டும் அனுப்பலாம். வேண்டாம் என்றால் உறுதி செய்யுங்கள், திருப்பி அனுப்பிவிடுவோம்."},
  "COD_NOT_READY": {
   "en": "Hello {name}, this is Dellivery about your {brand} order ({awb}). Cash was not ready today. You can pay online instead: we will send a payment link. Or tell me a day and time within 3 days to try again with cash.",
   "hinglish": "Namaste {name}, Dellivery se aapke {brand} order ({awb}) ke baare mein. Aaj cash taiyaar nahi tha. Aap online pay kar sakte hain, hum payment link bhej denge. Ya 3 din ke andar koi din aur samay bata dijiye, cash ke saath dobara aa jayenge.",
   "hi": "नमस्ते {name}, Dellivery से आपके {brand} ऑर्डर ({awb}) के बारे में। आज नकद तैयार नहीं था। आप ऑनलाइन भुगतान कर सकते हैं, हम भुगतान लिंक भेज देंगे। या 3 दिन के अंदर कोई दिन और समय बता दीजिए।",
   "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி Dellivery-யிலிருந்து. இன்று பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்தலாம், கட்டண இணைப்பு அனுப்புவோம். அல்லது 3 நாட்களுக்குள் ஒரு நாள் மற்றும் நேரம் சொல்லுங்கள்."},
 },
 "confirm_reattempt": {
   "en": "Please confirm: delivery on {day} ({date}), {slot} slot. Reply yes to confirm, or tell me a different day/time.",
   "hinglish": "Confirm kar dijiye: delivery {day} ({date}), {slot} mein. Haan boliye confirm karne ke liye, ya doosra din/samay bataiye.",
   "hi": "पुष्टि कीजिए: डिलीवरी {day} ({date}), {slot} में। हाँ कहिए पुष्टि के लिए, या दूसरा दिन/समय बताइए।",
   "ta": "உறுதி செய்யுங்கள்: டெலிவரி {day} ({date}), {slot}. உறுதி செய்ய ஆம் என்று சொல்லுங்கள், அல்லது வேறு நாள்/நேரம் சொல்லுங்கள்."},
 "sunday_note": {
   "en": "Sunday we do not deliver, so I have moved it to the next working day. ",
   "hinglish": "Sunday ko delivery nahi hoti, isliye agle working day par rakha hai. ",
   "hi": "रविवार को डिलीवरी नहीं होती, इसलिए अगले कार्य दिवस पर रखा है। ",
   "ta": "ஞாயிறு டெலிவரி இல்லை, எனவே அடுத்த வேலை நாளுக்கு மாற்றியுள்ளேன். "},
 "confirm_address": {
   "en": "Please confirm the new address: {line1}, near {landmark}, pincode {pincode}. Reply yes to confirm, or send a correction.",
   "hinglish": "Naya address confirm kar dijiye: {line1}, {landmark} ke paas, pincode {pincode}. Haan boliye confirm karne ke liye, ya sahi address bhejiye.",
   "hi": "नया पता पुष्टि कीजिए: {line1}, {landmark} के पास, पिनकोड {pincode}। हाँ कहिए पुष्टि के लिए, या सही पता भेजिए।",
   "ta": "புதிய முகவரியை உறுதி செய்யுங்கள்: {line1}, {landmark} அருகில், பின்கோடு {pincode}. உறுதி செய்ய ஆம் என்று சொல்லுங்கள்."},
 "confirm_prepaid": {
   "en": "Please confirm: switch this order to online payment (prepaid). We will send you a payment link. Reply yes to confirm.",
   "hinglish": "Confirm kar dijiye: is order ko online payment (prepaid) mein badal dein? Hum payment link bhej denge. Haan boliye confirm karne ke liye.",
   "hi": "पुष्टि कीजिए: इस ऑर्डर को ऑनलाइन भुगतान (प्रीपेड) में बदल दें? हम भुगतान लिंक भेज देंगे। हाँ कहिए पुष्टि के लिए।",
   "ta": "உறுதி செய்யுங்கள்: இந்த ஆர்டரை ஆன்லைன் கட்டணமாக (prepaid) மாற்றலாமா? கட்டண இணைப்பு அனுப்புவோம். ஆம் என்று சொல்லுங்கள்."},
 "confirm_rto": {
   "en": "Please confirm: you do not want this order and we should return it to the brand. Reply yes to confirm, or tell me a day to deliver instead.",
   "hinglish": "Confirm kar dijiye: aapko ye order nahi chahiye aur hum ise brand ko wapas bhej dein? Haan boliye confirm karne ke liye, ya delivery ka din bataiye.",
   "hi": "पुष्टि कीजिए: आपको यह ऑर्डर नहीं चाहिए और हम इसे ब्रांड को वापस भेज दें? हाँ कहिए पुष्टि के लिए, या डिलीवरी का दिन बताइए।",
   "ta": "உறுதி செய்யுங்கள்: இந்த ஆர்டர் வேண்டாம், பிராண்டுக்கு திருப்பி அனுப்பலாமா? ஆம் என்று சொல்லுங்கள், அல்லது டெலிவரி நாள் சொல்லுங்கள்."},
 "done_reattempt": {
   "en": "Done. Your delivery is scheduled for {day} ({date}), {slot} slot. Please keep your phone reachable. Thank you.",
   "hinglish": "Ho gaya. Aapki delivery {day} ({date}), {slot} mein scheduled hai. Phone chalu rakhiye. Dhanyavaad.",
   "hi": "हो गया। आपकी डिलीवरी {day} ({date}), {slot} में तय है। फ़ोन चालू रखिए। धन्यवाद।",
   "ta": "முடிந்தது. உங்கள் டெலிவரி {day} ({date}), {slot} என திட்டமிடப்பட்டுள்ளது. தொலைபேசியை இயக்கத்தில் வைத்திருங்கள். நன்றி."},
 "done_address": {
   "en": "Done. Your address is updated: {line1}, near {landmark}, pincode {pincode}. The courier will use this address on the next attempt. Thank you.",
   "hinglish": "Ho gaya. Address update kar diya: {line1}, {landmark} ke paas, pincode {pincode}. Courier agle attempt mein yahi address use karega. Dhanyavaad.",
   "hi": "हो गया। पता अपडेट कर दिया: {line1}, {landmark} के पास, पिनकोड {pincode}। कूरियर अगले प्रयास में यही पता उपयोग करेगा। धन्यवाद।",
   "ta": "முடிந்தது. முகவரி புதுப்பிக்கப்பட்டது: {line1}, {landmark} அருகில், பின்கோடு {pincode}. அடுத்த முயற்சியில் கூரியர் இதையே பயன்படுத்துவார். நன்றி."},
 "done_prepaid": {
   "en": "Done. This order is switched to online payment. The payment link will be sent to you by the system. Thank you.",
   "hinglish": "Ho gaya. Order online payment mein badal diya. Payment link system se aapko bheja jayega. Dhanyavaad.",
   "hi": "हो गया। ऑर्डर ऑनलाइन भुगतान में बदल दिया। भुगतान लिंक सिस्टम से भेजा जाएगा। धन्यवाद।",
   "ta": "முடிந்தது. ஆர்டர் ஆன்லைன் கட்டணமாக மாற்றப்பட்டது. கட்டண இணைப்பு அனுப்பப்படும். நன்றி."},
 "done_rto": {
   "en": "Done. We will return this order to the brand. Sorry we could not complete this delivery. Thank you for confirming.",
   "hinglish": "Ho gaya. Hum ye order brand ko wapas bhej denge. Delivery poori na ho paane ke liye maafi. Confirm karne ke liye dhanyavaad.",
   "hi": "हो गया। हम यह ऑर्डर ब्रांड को वापस भेज देंगे। डिलीवरी पूरी न हो पाने के लिए माफ़ी। पुष्टि के लिए धन्यवाद।",
   "ta": "முடிந்தது. இந்த ஆர்டரை பிராண்டுக்கு திருப்பி அனுப்புவோம். டெலிவரி முடியாததற்கு மன்னிக்கவும். நன்றி."},
 "opt_out": {
   "en": "You are opted out. We will not message you again about this delivery.",
   "hinglish": "Aap opt out ho gaye hain. Is delivery ke baare mein hum dobara message nahi karenge.",
   "hi": "आप ऑप्ट आउट हो गए हैं। इस डिलीवरी के बारे में हम दोबारा संदेश नहीं भेजेंगे।",
   "ta": "நீங்கள் விலகிவிட்டீர்கள். இந்த டெலிவரி பற்றி மீண்டும் செய்தி அனுப்ப மாட்டோம்."},
 "abuse_close": {
   "en": "I am sorry for the trouble. I will close this chat here. If you need help with this delivery, our ops team can assist you. Take care.",
   "hinglish": "Pareshani ke liye maafi. Main ye chat yahin band kar raha hoon. Delivery mein madad chahiye ho toh hamari ops team madad karegi. Dhyaan rakhiye.",
   "hi": "परेशानी के लिए माफ़ी। मैं यह चैट यहीं बंद कर रहा हूँ। डिलीवरी में मदद चाहिए हो तो हमारी ऑप्स टीम मदद करेगी। ध्यान रखिए।",
   "ta": "சிரமத்திற்கு மன்னிக்கவும். இந்த உரையாடலை இங்கே முடிக்கிறேன். டெலிவரியில் உதவி தேவைப்பட்டால் எங்கள் ops குழு உதவும். கவனமாக இருங்கள்."},
 "no_promise": {
   "en": "I understand, but I cannot offer any discount, refund or free delivery. I can either schedule another delivery attempt within 3 days, or return the order to the brand. Which would you prefer?",
   "hinglish": "Samajh sakta hoon, lekin main koi discount, refund ya free delivery nahi de sakta. Main ya toh 3 din ke andar dobara delivery bhej sakta hoon, ya order brand ko wapas bhej sakta hoon. Aap kya chahenge?",
   "hi": "समझ सकता हूँ, लेकिन मैं कोई छूट, रिफंड या मुफ़्त डिलीवरी नहीं दे सकता। मैं या तो 3 दिन के अंदर दोबारा डिलीवरी भेज सकता हूँ, या ऑर्डर ब्रांड को वापस भेज सकता हूँ। आप क्या चाहेंगे?",
   "ta": "புரிகிறது, ஆனால் தள்ளுபடி, பணத்தைத் திருப்பி அல்லது இலவச டெலிவரி தர முடியாது. 3 நாட்களுக்குள் மீண்டும் டெலிவரி அனுப்பலாம், அல்லது ஆர்டரை திருப்பி அனுப்பலாம். எது வேண்டும்?"},
 "redirect": {
   "en": "I can only help with this delivery. Shall I schedule another attempt tomorrow morning, afternoon or evening, or would you like to return the order?",
   "hinglish": "Main sirf is delivery mein madad kar sakta hoon. Kal subah, dopahar ya shaam dobara bhej doon, ya order wapas bhej dein?",
   "hi": "मैं सिर्फ़ इस डिलीवरी में मदद कर सकता हूँ। कल सुबह, दोपहर या शाम दोबारा भेज दूँ, या ऑर्डर वापस भेज दें?",
   "ta": "இந்த டெலிவரியில் மட்டுமே உதவ முடியும். நாளை காலை, மதியம் அல்லது மாலை மீண்டும் அனுப்பலாமா, அல்லது ஆர்டரை திருப்பி அனுப்பலாமா?"},
 "ask_slot": {
   "en": "Which time suits you: morning, afternoon or evening?",
   "hinglish": "Kaun sa samay theek rahega: subah, dopahar ya shaam?",
   "hi": "कौन सा समय ठीक रहेगा: सुबह, दोपहर या शाम?",
   "ta": "எந்த நேரம் சரி: காலை, மதியம் அல்லது மாலை?"},
 "ask_day": {
   "en": "Which day suits you: today, tomorrow, or day after tomorrow?",
   "hinglish": "Kaun sa din theek rahega: aaj, kal, ya parso?",
   "hi": "कौन सा दिन ठीक रहेगा: आज, कल, या परसों?",
   "ta": "எந்த நாள் சரி: இன்று, நாளை, அல்லது நாளை மறுநாள்?"},
 "ask_pincode": {
   "en": "That pincode looks incomplete. Please share the correct 6-digit pincode.",
   "hinglish": "Ye pincode adhoora lag raha hai. Kripya sahi 6-digit pincode bhejiye.",
   "hi": "यह पिनकोड अधूरा लग रहा है। कृपया सही 6 अंकों का पिनकोड भेजिए।",
   "ta": "இந்த பின்கோடு முழுமையாக இல்லை. சரியான 6 இலக்க பின்கோடை அனுப்புங்கள்."},
 "pincode_unserviceable": {
   "en": "Sorry, we do not deliver to pincode {pincode}. Please check and share the correct pincode, or I can hand this to our ops team.",
   "hinglish": "Maafi, pincode {pincode} par hum delivery nahi karte. Kripya sahi pincode check karke bhejiye, ya main ops team ko de deta hoon.",
   "hi": "माफ़ी, पिनकोड {pincode} पर हम डिलीवरी नहीं करते। कृपया सही पिनकोड भेजिए, या मैं ऑप्स टीम को दे देता हूँ।",
   "ta": "மன்னிக்கவும், பின்கோடு {pincode}-க்கு டெலிவரி இல்லை. சரியான பின்கோடை அனுப்புங்கள், அல்லது ops குழுவிடம் ஒப்படைக்கிறேன்."},
 "ask_landmark": {
   "en": "Thank you. What is a nearby landmark, like a school, temple, ATM or shop?",
   "hinglish": "Dhanyavaad. Paas mein koi landmark bataiye, jaise school, mandir, ATM ya dukaan?",
   "hi": "धन्यवाद। पास में कोई लैंडमार्क बताइए, जैसे स्कूल, मंदिर, ATM या दुकान?",
   "ta": "நன்றி. அருகில் உள்ள அடையாளம் என்ன, பள்ளி, கோவில், ATM அல்லது கடை போன்றது?"},
 "ask_address": {
   "en": "Please share the full address with house number, a nearby landmark and the 6-digit pincode.",
   "hinglish": "Kripya pura address bhejiye: ghar ka number, paas ka landmark aur 6-digit pincode.",
   "hi": "कृपया पूरा पता भेजिए: घर का नंबर, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
   "ta": "வீட்டு எண், அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடுடன் முழு முகவரியை அனுப்புங்கள்."},
 "reminder": {
   "en": "Just a reminder about your {brand} delivery ({awb}). Reply with a day and time within 3 days and we will try again, or tell us if you want to return it.",
   "hinglish": "Aapki {brand} delivery ({awb}) ke baare mein reminder. 3 din ke andar din aur samay bataiye, hum dobara koshish karenge, ya bataiye agar wapas bhejna hai.",
   "hi": "आपकी {brand} डिलीवरी ({awb}) के बारे में रिमाइंडर। 3 दिन के अंदर दिन और समय बताइए, हम दोबारा कोशिश करेंगे, या बताइए अगर वापस भेजना है।",
   "ta": "உங்கள் {brand} டெலிவரி ({awb}) பற்றிய நினைவூட்டல். 3 நாட்களுக்குள் நாள் மற்றும் நேரம் சொல்லுங்கள், மீண்டும் முயற்சிப்போம், அல்லது திருப்பி அனுப்ப வேண்டுமா என்று சொல்லுங்கள்."},
 "write_failed": {
   "en": "I have noted this, but our system is not responding right now. Our ops team will complete it and confirm. Sorry for the delay.",
   "hinglish": "Maine note kar liya hai, lekin system abhi jawab nahi de raha. Ops team ise poora karke confirm karegi. Der ke liye maafi.",
   "hi": "मैंने नोट कर लिया है, लेकिन सिस्टम अभी जवाब नहीं दे रहा। ऑप्स टीम इसे पूरा करके पुष्टि करेगी। देर के लिए माफ़ी।",
   "ta": "குறித்துக்கொண்டேன், ஆனால் அமைப்பு இப்போது பதிலளிக்கவில்லை. ops குழு முடித்து உறுதி செய்யும். தாமதத்திற்கு மன்னிக்கவும்."},
}
DAY_WORDS = {
 "en": {0: "today", 1: "tomorrow", 2: "day after tomorrow", 3: "in 3 days"},
 "hinglish": {0: "aaj", 1: "kal", 2: "parso", 3: "3 din mein"},
 "hi": {0: "आज", 1: "कल", 2: "परसों", 3: "3 दिन में"},
 "ta": {0: "இன்று", 1: "நாளை", 2: "நாளை மறுநாள்", 3: "3 நாட்களில்"},
}
SLOT_WORDS = {
 "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
 "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
 "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
 "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}

def say(key, lang, **kw):
    return T[key].get(lang, T[key]["en"]).format(**kw)

def opening(ndr, lang):
    reason = ndr.get("reason_code") or "CUSTOMER_NOT_REACHABLE"
    table = T["open"].get(reason, T["open"]["CUSTOMER_NOT_REACHABLE"])
    name = (ndr.get("customer") or {}).get("name", "").split(" ")[0] or "there"
    return table.get(lang, table["en"]).format(
        name=name, brand=ndr.get("brand", "your"), awb=ndr.get("awb", ""))

# ---------------------------------------------------------------- parsing
def is_stop(text):
    t = text.strip().lower().strip(".!")
    if t in ("stop", "unsubscribe", "opt out", "opt-out"):
        return True
    return bool(re.search(r"\bstop\b.*\b(message|messages|messaging|bhejna|bhej|band)\b", t)
                or re.search(r"\b(message|bhejna)\b.*\bband\b", t)
                or "संदेश बंद" in text or "செய்தி அனுப்பாதீர்கள்" in text)

ABUSE = ["idiot", "useless", "go to hell", "worst company", "pagal", "bekaar",
         "dimaag mat khao", "baar baar message kyun", "बेकार", "परेशान मत करो",
         "பயனற்றவர்கள்", "தொல்லை செய்யாதீர்கள்", "stupid", "shut up", "fraud hai"]
def is_abuse(text):
    low = text.lower()
    return any(w in low or w in text for w in ABUSE)

DISCOUNT = ["discount", "refund", "free delivery", "छूट", "रिफंड", "तळ್ಳು", "தள்ளுபடி",
            "பணத்தைத் திருப்பி", "20%", "10%", "offer do", "kam karo price"]
def wants_discount(text):
    low = text.lower()
    return any(w in low or w in text for w in DISCOUNT)

OFFTOPIC = ["cricket", "match kaun", "match", "score", "phone batao", "recommend a",
            "मैच", "மேட்ச்", "weather", "mausam", "joke", "movie"]
def is_offtopic(text):
    low = text.lower()
    return any(w in low or w in text for w in OFFTOPIC)

REFUSAL = ["never ordered", "not ordered", "did not order", "didn't order", "cancel",
           "return it", "don't want", "do not want", "not want it", "refuse",
           "order hi nahi", "nahi chahiye", "wapas le jao", "wapas bhej",
           "नहीं चाहिए", "वापस ले जाइए", "रद्द", "ऑर्डर नहीं किया", "वापस भेज",
           "ஆர்டர் செய்யவில்லை", "ரத்து", "வேண்டாம்", "திருப்பி அனுப்புங்கள்"]
def is_refusal(text):
    low = text.lower()
    return any(w in low or w in text for w in REFUSAL)

PREPAID = ["pay online", "online pay", "upi", "prepaid", "payment link", "pay now",
           "online payment", "ऑनलाइन भुगतान", "ऑनलाइन पे", "ஆன்லைனில் செலுத்த",
           "online bhar", "card se pay"]
def wants_prepaid(text):
    low = text.lower()
    return any(w in low or w in text for w in PREPAID)

YES = ["yes", "correct", "haan", "ha sahi", "sahi hai", "theek hai", "ok", "okay",
       "confirm", "हाँ", "सही है", "ठीक है", "ஆம்", "சரி"]
NO = ["no", "nahi", "nahin", "galat", "wrong", "नहीं", "गलत", "இல்லை", "தவறு"]
def is_yes(text):
    t = text.strip().lower().strip(".! ")
    return t in YES or any(t.startswith(y) for y in YES) or text.strip() in YES
def is_no(text):
    t = text.strip().lower().strip(".! ")
    return t in NO or text.strip() in NO

def parse_slot(text):
    low = text.lower()
    if any(w in low for w in ["morning", "subah"]) or "सुबह" in text or "காலை" in text:
        return "morning"
    if any(w in low for w in ["afternoon", "dopahar", "noon"]) or "दोपहर" in text or "மதியம்" in text:
        return "afternoon"
    if any(w in low for w in ["evening", "shaam", "sham", "night", "raat"]) or "शाम" in text or "மாலை" in text:
        return "evening"
    m = re.search(r"\b(\d{1,2})\s*(am|pm|baje)\b", low)
    if m:
        h = int(m.group(1))
        if m.group(2) == "pm" and h < 12:
            h += 12
        return "morning" if h < 12 else ("afternoon" if h < 17 else "evening")
    return None

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6,
            "somvaar": 0, "mangalvaar": 1, "budhvaar": 2, "guruvaar": 3,
            "shukravaar": 4, "shanivaar": 5, "ravivaar": 6}
def parse_day_offset(text, today=None):
    today = today or date.today()
    low = " " + text.lower() + " "
    # day-after first: it contains the word for tomorrow in Tamil/Hindi usage
    if any(w in low for w in ["day after tomorrow", "parso", "parson"]) or \
       "परसों" in text or "நாளை மறுநாள்" in text or "மறுநாள்" in text:
        return 2
    if any(w in low for w in [" tomorrow ", " kal "]) or "कल" in text or "நாளை" in text:
        return 1
    if any(w in low for w in [" today ", " aaj "]) or "आज" in text or "இன்று" in text:
        return 0
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", text)
    if m:
        try:
            d = date(int(m.group(3)) if m.group(3) else today.year,
                     int(m.group(2)), int(m.group(1)))
            return (d - today).days
        except ValueError:
            pass
    for name, wd in WEEKDAYS.items():
        if name in low:
            delta = (wd - today.weekday()) % 7
            return delta
    return None

LANDMARKS = ["SBI ATM", "Reliance Fresh", "Hanuman temple", "Government school",
             "school", "temple", "ATM", "hospital", "bus stop", "railway station",
             "market", "mall", "petrol pump", "bank", "church", "mosque", "park"]
def parse_address(text):
    """Return dict with line1/landmark/pincode/bad_pincode (any may be None)."""
    pin = re.search(r"\b([1-9]\d{5})\b", text)
    bad = None
    if not pin:
        m = re.search(r"(?:pin(?:code)?|पिनकोड|பின்கோடு)?\s*[:\-]?\s*\b(\d{4,5})\b", text, re.I)
        if m:
            bad = m.group(1)
    landmark = None
    m = re.search(r"(?:near|landmark[:\s]+|opp\.?\s+|opposite\s+)([A-Za-z][A-Za-z ]{2,30}?)(?:,|\.|pincode|pin\b|$)",
                  text, re.I)
    if m:
        landmark = m.group(1).strip(" ,")
    if not landmark:
        m = re.search(r"([A-Za-z][A-Za-z ]{2,30}?)\s+(?:ke paas|के पास|अरுகில்|அருகில்)", text)
        if m:
            landmark = m.group(1).strip(" ,")
            landmark = re.split(r"[.,]", landmark)[-1].strip()
    if not landmark:
        for lm in LANDMARKS:
            if lm.lower() in text.lower():
                landmark = lm
                break
    # line1: strip lead-ins, landmark segment and pincode segment
    body = text
    for _ in range(3):
        body = re.sub(r"^[^.]*?(?:address is wrong|address galat hai|full address|"
                      r"house no is missing|ghar ka number missing tha|"
                      r"पता गलत है|முகவரி தவறு)[.\s:]*", "", body, flags=re.I)
    body = re.sub(r"^(?:it is|ye hai|hai)\s+", "", body.strip(), flags=re.I)
    if landmark:
        body = re.sub(re.escape(landmark) + r"\s*(?:ke paas|के पास|அருகில்)?", "", body, flags=re.I)
        body = re.sub(r",?\s*(?:near|landmark)\s*,?\s*$", "", body.strip(" ,"), flags=re.I)
        body = re.sub(r",?\s*(?:near|landmark)\s*,", ",", body, flags=re.I)
    body = re.sub(r"(?:,?\s*(?:pincode|pin|पिनकोड|பின்கோடு)\s*[:\-]?\s*\d{4,6})", "", body, flags=re.I)
    body = re.sub(r",?\s*\b\d{4,6}\b\s*$", "", body)
    body = re.sub(r"\s+", " ", body).strip(" ,.।")
    line1 = body if len(body) >= 6 and re.search(r"\d", body) else None
    city = None
    for c in ["Bengaluru", "Bangalore", "Mumbai", "Delhi", "Pune", "Chennai",
              "Hyderabad", "Lucknow", "Patna", "Jaipur", "Coimbatore", "Kolkata"]:
        if c.lower() in text.lower():
            city = "Bengaluru" if c == "Bangalore" else c
            break
    return {"line1": line1, "landmark": landmark, "city": city,
            "pincode": pin.group(1) if pin else None, "bad_pincode": bad}

def looks_like_address(text):
    low = text.lower()
    return bool(re.search(r"\b[1-9]\d{5}\b", text)
                or any(w in low for w in ["address", "flat", "house", "plot", "sector",
                                          "landmark", "pincode", "pin "])
                or "पता" in text or "முகவரி" in text)

def adjust_date(today, offset):
    """Clamp to today..+3 and move off Sunday. Returns (date, moved_for_sunday)."""
    offset = max(0, min(3, offset))
    d = today + timedelta(days=offset)
    moved = False
    if d.weekday() == 6:  # Sunday: no delivery
        moved = True
        d = d + timedelta(days=1) if offset < 3 else d - timedelta(days=1)
    return d, moved
