import type { Category, ComplaintStatus, Language, MealType, Priority } from '../types/api'

const en = {
  intro: 'What do you need from the mess?',
  introHelp: 'Tap the mic and speak, or type. For example:',
  examples: [
    'What’s for dinner tonight?',
    'The dal at lunch was too salty',
    'Can we have fruit at breakfast?',
  ],

  quickMenu: 'Today’s menu',
  quickReport: 'Report a problem',
  quickTrack: 'Track a complaint',
  quickSuggest: 'Make a suggestion',
  askProblem: 'What went wrong, and at which meal?',
  askSuggestion: 'What would you like the mess to change?',

  idle: 'Tap the mic and speak',
  listening: 'Listening. Tap again when you finish.',
  review: 'Check the text, fix it if needed, then send.',
  processing: 'Working on it…',
  speaking: 'Speaking',

  micStart: 'Start speaking',
  micStop: 'Stop listening',
  stopSpeaking: 'Stop speaking',
  inputLabel: 'Your message',
  inputPlaceholder: 'Or type here',
  send: 'Send',
  retry: 'Try again',
  soundOn: 'Voice replies are on',
  soundOff: 'Voice replies are off',
  language: 'Language',
  clear: 'Clear chat',
  you: 'You',
  close: 'Close',

  submit: 'Submit',
  discard: 'Don’t submit',
  // Sent as the student's message by the two buttons above.
  submitMessage: 'Yes, submit it',
  discardMessage: 'No, cancel it',
  notSubmitted: 'Not submitted yet',
  draftHint: 'To change something, just say what is wrong.',

  ticket: 'Complaint ticket',
  category: 'About',
  meal: 'Meal',
  when: 'Date',
  priority: 'Priority',
  status: 'Status',
  note: 'Note from the mess',
  refresh: 'Check status again',
  keepCode: 'Keep this ID. It is saved on this device too.',

  trackTitle: 'Track a complaint',
  trackLabel: 'Ticket ID',
  trackButton: 'Find',
  yourTickets: 'From this device',

  menuTitle: 'Menu',
  menuMissing: 'The mess has not updated this menu yet.',
  demo: 'Demo data',

  meals: { breakfast: 'Breakfast', lunch: 'Lunch', dinner: 'Dinner' } as Record<MealType, string>,
  statuses: {
    new: 'New',
    acknowledged: 'Acknowledged',
    in_progress: 'In progress',
    resolved: 'Resolved',
  } as Record<ComplaintStatus, string>,
  priorities: { normal: 'Normal', high: 'High' } as Record<Priority, string>,
  categories: {
    food_quality: 'Food quality',
    contamination: 'Food contamination',
    hygiene: 'Hygiene',
    quantity: 'Quantity',
    timing: 'Timing',
    staff_behaviour: 'Staff behaviour',
    other: 'Other',
  } as Record<Category, string>,

  errors: {
    network: 'Can’t reach MessMate. Check your connection and try again.',
    timeout: 'That took too long. Try again.',
    llm_not_configured:
      'The assistant is not set up on the server yet. Today’s menu and complaint tracking still work.',
    llm_timeout: 'The assistant took too long to answer. Try again.',
    llm_rate_limited: 'Too many requests right now. Wait a minute and try again.',
    llm_unavailable: 'The assistant is not available right now. Try again in a moment.',
    database_error: 'The database had a problem and nothing was saved. Try again.',
    request_too_large: 'That message is too long. Shorten it and try again.',
    invalid_request: 'That message could not be sent. Shorten it and try again.',
    not_found: 'No complaint has that ID. Check it and try again.',
    server_error: 'Something went wrong on the server. Try again.',

    'mic-unsupported': 'This browser can’t listen. Type instead, or open MessMate in Chrome.',
    'mic-insecure': 'The mic needs a secure https address. Type instead.',
    'mic-denied': 'The mic is blocked. Allow it in your browser’s site settings, or type instead.',
    'mic-missing': 'No microphone was found. Type instead.',
    'mic-no-speech': 'Didn’t hear anything. Tap the mic and try again.',
    'mic-network': 'Speech recognition needs internet. Check your connection or type instead.',
    'mic-language': 'This browser can’t recognise this language. Type instead.',
    'mic-failed': 'The mic stopped unexpectedly. Try again or type instead.',
    'voice-unsupported': 'This browser can’t read replies aloud.',
    'voice-missing': 'This device has no voice for this language, so replies are text only.',
    'voice-failed': 'The reply could not be read aloud. You can still read it here.',
  } as Record<string, string>,
}

export type Copy = typeof en

const hi: Copy = {
  intro: 'मेस से जुड़ी क्या बात है?',
  introHelp: 'माइक दबाकर बोलें, या टाइप करें। जैसे:',
  examples: ['आज रात खाने में क्या है?', 'लंच की दाल में नमक बहुत ज़्यादा था', 'नाश्ते में फल मिल सकते हैं क्या?'],

  quickMenu: 'आज का मेन्यू',
  quickReport: 'समस्या बताएँ',
  quickTrack: 'शिकायत ट्रैक करें',
  quickSuggest: 'सुझाव दें',
  askProblem: 'क्या समस्या थी, और किस समय के खाने में?',
  askSuggestion: 'आप मेस में क्या बदलाव चाहते हैं?',

  idle: 'माइक दबाएँ और बोलें',
  listening: 'सुन रहा हूँ। बोलने के बाद फिर दबाएँ।',
  review: 'लिखा हुआ देख लें, ज़रूरत हो तो ठीक करें, फिर भेजें।',
  processing: 'देख रहा हूँ…',
  speaking: 'बोल रहा हूँ',

  micStart: 'बोलना शुरू करें',
  micStop: 'सुनना बंद करें',
  stopSpeaking: 'आवाज़ रोकें',
  inputLabel: 'आपका संदेश',
  inputPlaceholder: 'या यहाँ टाइप करें',
  send: 'भेजें',
  retry: 'फिर कोशिश करें',
  soundOn: 'आवाज़ में जवाब चालू है',
  soundOff: 'आवाज़ में जवाब बंद है',
  language: 'भाषा',
  clear: 'चैट साफ़ करें',
  you: 'आप',
  close: 'बंद करें',

  submit: 'जमा करें',
  discard: 'जमा न करें',
  submitMessage: 'हाँ, जमा कर दो',
  discardMessage: 'नहीं, रहने दो',
  notSubmitted: 'अभी जमा नहीं हुई',
  draftHint: 'कुछ बदलना हो तो बोलकर बताएँ।',

  ticket: 'शिकायत का टिकट',
  category: 'किस बारे में',
  meal: 'खाना',
  when: 'तारीख',
  priority: 'प्राथमिकता',
  status: 'स्थिति',
  note: 'मेस का नोट',
  refresh: 'स्थिति फिर देखें',
  keepCode: 'यह आईडी संभालकर रखें। यह इस फ़ोन में भी सेव है।',

  trackTitle: 'शिकायत ट्रैक करें',
  trackLabel: 'टिकट आईडी',
  trackButton: 'खोजें',
  yourTickets: 'इस फ़ोन से की गई',

  menuTitle: 'मेन्यू',
  menuMissing: 'मेस ने यह मेन्यू अभी अपडेट नहीं किया है।',
  demo: 'डेमो डेटा',

  meals: { breakfast: 'नाश्ता', lunch: 'लंच', dinner: 'डिनर' },
  statuses: {
    new: 'नई',
    acknowledged: 'देख ली गई',
    in_progress: 'काम चल रहा है',
    resolved: 'हल हो गई',
  },
  priorities: { normal: 'सामान्य', high: 'हाई' },
  categories: {
    food_quality: 'खाने की क्वालिटी',
    contamination: 'खाने में गंदगी या मिलावट',
    hygiene: 'साफ़-सफ़ाई',
    quantity: 'खाने की मात्रा',
    timing: 'समय',
    staff_behaviour: 'स्टाफ़ का व्यवहार',
    other: 'अन्य',
  },

  errors: {
    network: 'MessMate से संपर्क नहीं हो रहा। इंटरनेट देखकर फिर कोशिश करें।',
    timeout: 'बहुत समय लग गया। फिर कोशिश करें।',
    llm_not_configured:
      'असिस्टेंट अभी सर्वर पर सेट नहीं है। आज का मेन्यू और शिकायत ट्रैकिंग फिर भी काम करेंगे।',
    llm_timeout: 'असिस्टेंट ने जवाब देने में बहुत समय लिया। फिर कोशिश करें।',
    llm_rate_limited: 'अभी बहुत सारे अनुरोध हैं। एक मिनट रुककर फिर कोशिश करें।',
    llm_unavailable: 'असिस्टेंट अभी उपलब्ध नहीं है। थोड़ी देर में फिर कोशिश करें।',
    database_error: 'डेटाबेस में दिक्कत आई और कुछ भी सेव नहीं हुआ। फिर कोशिश करें।',
    request_too_large: 'संदेश बहुत लंबा है। छोटा करके फिर भेजें।',
    invalid_request: 'यह संदेश नहीं भेजा जा सका। छोटा करके फिर भेजें।',
    not_found: 'इस आईडी की कोई शिकायत नहीं है। आईडी जाँचकर फिर कोशिश करें।',
    server_error: 'सर्वर पर कुछ गड़बड़ हुई। फिर कोशिश करें।',

    'mic-unsupported': 'यह ब्राउज़र सुन नहीं सकता। टाइप करें, या MessMate को Chrome में खोलें।',
    'mic-insecure': 'माइक के लिए https पता ज़रूरी है। टाइप करें।',
    'mic-denied': 'माइक बंद है। ब्राउज़र की साइट सेटिंग में अनुमति दें, या टाइप करें।',
    'mic-missing': 'कोई माइक नहीं मिला। टाइप करें।',
    'mic-no-speech': 'कुछ सुनाई नहीं दिया। माइक दबाकर फिर बोलें।',
    'mic-network': 'आवाज़ पहचानने के लिए इंटरनेट चाहिए। कनेक्शन देखें या टाइप करें।',
    'mic-language': 'यह ब्राउज़र इस भाषा को नहीं पहचानता। टाइप करें।',
    'mic-failed': 'माइक अचानक रुक गया। फिर कोशिश करें या टाइप करें।',
    'voice-unsupported': 'यह ब्राउज़र जवाब बोलकर नहीं सुना सकता।',
    'voice-missing': 'इस फ़ोन में इस भाषा की आवाज़ नहीं है, इसलिए जवाब सिर्फ़ लिखकर आएँगे।',
    'voice-failed': 'जवाब बोला नहीं जा सका। आप इसे यहाँ पढ़ सकते हैं।',
  },
}

export const copyFor = (language: Language): Copy => (language === 'hi-IN' ? hi : en)

export const errorText = (copy: Copy, code: string): string =>
  copy.errors[code] ?? copy.errors.server_error

export function formatDay(isoDate: string, language: Language): string {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString(language, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
}
