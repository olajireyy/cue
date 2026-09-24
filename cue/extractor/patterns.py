r"""
patterns.py - All the regex patterns Cue uses to find dates, times, and locations in messages.

HOW REGEX WORKS (quick recap):
    \d        = any digit (0-9)
    \d{1,2}   = one or two digits (matches "3" or "14")
    \d{2}     = exactly two digits
    \s        = any whitespace (space, tab)
    \s*       = zero or more spaces (optional space)
    \s+       = one or more spaces (required space)
    (a|b)     = "a" or "b"
    (...)     = capture group — saves what's inside for later
    (?:...)   = non-capture group — groups things but doesn't save
    ?         = makes the thing before it optional
    \b        = word boundary — makes sure we match whole words, not parts of words
                e.g., \bam\b matches "am" but NOT "game" or "ambulance"

We use re.compile() to pre-build each pattern. This is faster when you
use the same pattern many times (which we will — every message gets checked).
"""

import re


# ============================================================
# TIME PATTERNS
# ============================================================

# Matches 12-hour time: "3pm", "3:00pm", "3:00 PM", "03:00 pm", "3:30am"
TIME_12H = re.compile(
    r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b',
    re.IGNORECASE
)

# Matches 24-hour time: "14:00", "09:30", "14:00 hrs", "9:00hrs"
TIME_24H = re.compile(
    r'\b(\d{1,2}):(\d{2})(?:\s*hrs?)?\b',
    re.IGNORECASE
)

# Matches time range: "3pm to 4pm", "3pm - 4pm", "3:00pm - 4:30pm", "10am to 11am", "10:00 - 11:30", "3 to 4pm", "3 - 4pm"
TIME_RANGE = re.compile(
    r'\b(?:from\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:-|-|to)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b',
    re.IGNORECASE
)

# Matches prepositional time without explicit am/pm: "at 10", "at 3", "@ 10", "@3", "by 6", "for 4"
# Preceded by 'at', '@', 'by', 'for' to avoid matching random numbers
TIME_PREP = re.compile(
    r'(?:\bat|@|\bby|\bfor)\s+(\d{1,2})(?::(\d{2}))?(?!\s*(?:st|nd|rd|th|\d|am|pm|min|minute|hour|hr|day|week|month|year|usd|ngn|eur|gbp|%))\b',
    re.IGNORECASE
)

# Matches general time of day indicator: "this morning", "tomorrow afternoon", "this evening", "tonight"
TIME_OF_DAY = re.compile(
    r'\b(?:in the\s+|this\s+|tomorrow\s+)?(morning|afternoon|evening|night|tonight)\b',
    re.IGNORECASE
)


# ============================================================
# DATE PATTERNS
# ============================================================

# Matches "day after tomorrow", "next tomorrow" (2 days ahead)
RELATIVE_DAY_AFTER = re.compile(
    r'\b(day after tomorrow|next tomorrow)\b',
    re.IGNORECASE
)

# Matches relative days: "tomorrow", "today", "tonight", "yesterday"
RELATIVE_DAY = re.compile(
    r'\b(today|tonight|tomorrow|yesterday)\b',
    re.IGNORECASE
)

# Matches "next Monday", "this Friday", "this coming Thursday", "coming Monday"
NEXT_DAY = re.compile(
    r'\b(?:next|this coming|this|coming)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\b',
    re.IGNORECASE
)

# Matches day names: "Monday", "Mon", "tuesday", "tue", etc.
DAY_NAME = re.compile(
    r'\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday'
    r'|mon|tue|wed|thu|fri|sat|sun)\b',
    re.IGNORECASE
)

# Matches relative offsets: "in 30 mins", "in 1 hour", "in 2 hours", "in 45 minutes"
RELATIVE_OFFSET = re.compile(
    r'\bin\s+(\d+)\s*(mins?|minutes?|hours?|hrs?)\b',
    re.IGNORECASE
)

# Matches numeric dates: "2026-08-20", "20/08/2026", "20-08-2026", "20.08.2026"
NUMERIC_DATE = re.compile(
    r'\b(\d{4})[-/\.](\d{1,2})[-/\.](\d{1,2})\b|\b(\d{1,2})[-/\.](\d{1,2})[-/\.](\d{4})\b'
)

# Matches "August 14th, 2026", "Aug 14", "august 20th", "September 1st", "Sept 20"
MONTH_DAY = re.compile(
    r'\b(january|february|march|april|may|june|july|august|september|october|november|december'
    r'|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?'
    r'\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{4}))?\b',
    re.IGNORECASE
)

# Matches "14th August 2026", "3rd September", "1 October", "20th Sept"
DAY_MONTH = re.compile(
    r'\b(\d{1,2})(?:st|nd|rd|th)?\s+'
    r'(?:of\s+)?'
    r'(january|february|march|april|may|june|july|august|september|october|november|december'
    r'|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?'
    r'(?:\s*,?\s*(\d{4}))?\b',
    re.IGNORECASE
)


# ============================================================
# LOCATION PATTERNS
# ============================================================

# Matches specific video conference & calendar links (Zoom, Google Meet, Teams, Webex, Calendly)
MEETING_URL_PATTERN = re.compile(
    r'https?://(?:[\w\-]+\.)*(?:zoom\.us|meet\.google\.com|teams\.microsoft\.com|teams\.live\.com|webex\.com|skype\.com|whereby\.com|chime\.aws|discord\.gg|calendly\.com|cal\.com)(?:/[^\s<>"\')]+)?',
    re.IGNORECASE
)

# Matches general URLs
URL_PATTERN = re.compile(r'https?://[^\s<>"\')]+')

# Matches explicit location headers: "Location: Room 302", "Venue: Main Auditorium", "Place: Starbucks"
LOCATION_EXPLICIT = re.compile(
    r'\b(?:location|venue|room|place|auditorium|hall)\s*[:=]\s*([^\n\r,;]+)',
    re.IGNORECASE
)

# Matches virtual platforms without direct link: "on Zoom", "via Google Meet", "on Teams"
PLATFORM_MENTION = re.compile(
    r'\b(?:on|via|through)\s+(zoom|google meet|teams|ms teams|microsoft teams|skype|discord|slack huddle|webex|whereby)\b',
    re.IGNORECASE
)

# Matches physical venues, rooms, halls, labs, offices, campuses
PHYSICAL_VENUE = re.compile(
    r'\b(?:in|at|held at)\s+(?:the\s+)?('
    r'conference room(?:\s+[A-Za-z0-9\-]+)?'
    r'|boardroom(?:\s+[A-Za-z0-9\-]+)?'
    r'|meeting room(?:\s+[A-Za-z0-9\-]+)?'
    r'|room\s+[A-Za-z0-9\-]+'
    r'|hall\s+[A-Za-z0-9\-]+'
    r'|lab\s+[A-Za-z0-9\-]+'
    r'|auditorium\b[^\n,\.;]*'
    r'|campus\b[^\n,\.;]*'
    r'|library\b[^\n,\.;]*'
    r'|office\b[^\n,\.;]*'
    r'|building\s+[A-Za-z0-9\-]+'
    r'|floor\s+\d+(?:[a-z]{2})?'
    r'|block\s+[A-Za-z0-9\-]+'
    r'|[A-Z][a-zA-Z0-9\s\-]{1,25}(?:\s+(?:Cafe|Café|Restaurant|Hotel|Hub|Center|Centre|HQ|Headquarters|Building|Tower|Plaza|Lounge|Space))'
    r')\b',
    re.IGNORECASE
)

# Matches physical street addresses: "at 123 Main St", "at 45 Broad Street"
PHYSICAL_ADDRESS = re.compile(
    r'\b(?:at|in)\s+(\d{1,5}\s+[A-Za-z0-9\s\-]+(?:\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Highway|Hwy|Close|Crescent|Way)))\b',
    re.IGNORECASE
)

# Matches simple prepositional locations e.g. "in Room 3", "at Starbucks"
LOCATION_IN = re.compile(
    r'\bin\s+(?:the\s+)?([A-Za-z0-9\s\-]{2,30}?)(?=\s+(?:tomorrow|today|tonight|on|by|at|\d{1,2}(?::\d{2})?\s*(?:am|pm)|[,\.\n\!;]|$))',
    re.IGNORECASE
)

LOCATION_AT = re.compile(
    r'\bat\s+(?:the\s+)?([A-Za-z0-9\s\-]{2,30}?)(?=\s+(?:tomorrow|today|tonight|on|by|at|\d{1,2}(?::\d{2})?\s*(?:am|pm)|[,\.\n\!;]|$))',
    re.IGNORECASE
)


# ============================================================
# NON-MEETING PATTERNS (Cancellations, Negations, Past, Queries, Idioms, Logistics)
# ============================================================

# Common event nouns representing scheduled gatherings
EVENT_NOUNS = (
    r'(?:meeting|call|standup|sync|class|session|event|discussion|interview|'
    r'webinar|demo|review|workshop|training|presentation|lecture|huddle|'
    r'consultation|appointment|1:1)'
)

# Cancellations & Postponements
CANCELLATION_PATTERN = re.compile(
    r'\b(?:cancel(?:led|ed|ing|s)?|call(?:ing|ed)?\s+off|call\s+off|postpon(?:ed?|ing|es)?'
    r'|rescheduled?\s+(?:from|away|to\s+a\s+later\s+date)|called\s+off)\b'
    rf'|\bno\s+{EVENT_NOUNS}\b'
    rf'|\b{EVENT_NOUNS}\s+(?:is|was|has\s+been)?\s*(?:cancelled|canceled|called\s+off|postponed)\b',
    re.IGNORECASE
)

# Explicit Negations / Declines / Unavailability
NEGATION_PATTERN = re.compile(
    rf'\b(?:not\s+(?:having|holding|attending|scheduling|hosting|joining|going\s+to\s+have))\s+(?:a|an|any|the|our)?\s*(?:[\w\-]+\s+)?(?:{EVENT_NOUNS})?\b'
    rf'|\b(?:don\'?t|do\s+not|won\'?t|will\s+not|didn\'?t|did\s+not)\s+(?:be\s+having|have|host|hold|plan|attend|join|schedule)\s+(?:any|a|an|the|our)?\s*(?:[\w\-]+\s+)?(?:{EVENT_NOUNS})?\b'
    r'|\b(?:aren\'?t|are\s+not|is\s+not|isn\'?t|was\s+not|wasn\'?t)\s+(?:having|meeting|holding|joining|taking\s+place)\b'
    rf'|\b(?:not\s+available\s+for|can\'?t\s+(?:make|attend|join|meet)|cannot\s+(?:make|attend|join|meet)|unable\s+to\s+(?:attend|make|join|meet))\s+(?:the|a|an|any|our)?\s*(?:[\w\-]+\s+)?(?:{EVENT_NOUNS})?\b',
    re.IGNORECASE
)

# Existence Inquiries (asking if an event exists, distinct from proposals like "Can we meet at 3pm?")
INQUIRY_PATTERN = re.compile(
    rf'\b(?:is\s+there\s+(?:a|an|any)?|do\s+we\s+have\s+(?:a|an|any)?|are\s+we\s+having\s+(?:a|an|any)?|was\s+there\s+(?:a|an|any)?|were\s+you\s+(?:at|in)|did\s+(?:we|anyone|they|you|somebody)\s+(?:have|schedule|hold|set\s+up|join|attend)|has\s+(?:anyone|anybody|somebody)\s+(?:scheduled|set\s+up)|any)\s+(?:[\w\-]+\s+)?{EVENT_NOUNS}\b[^\?]*\?',
    re.IGNORECASE
)

# Past tense & Completed Events
PAST_EVENT_PATTERN = re.compile(
    r'\b(?:yesterday|earlier\s+today|last\s+(?:week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b'
    rf'|\b(?:the|our|that|yesterday\'?s|earlier)\s+{EVENT_NOUNS}\s+(?:was\s+(?:great|good|held|done|cancelled|productive)|went|ended|finished|concluded|took\s+place)\b'
    r'|\b(?:already|previously)\s+(?:had|met|called|finished|concluded|held|attended|joined)\b'
    rf'|\b(?:had|held|joined|attended)\s+(?:the|a|an|our|yesterday\'?s)\s+{EVENT_NOUNS}\b'
    rf'|\b(?:notes|minutes|recording|summary|transcript|recap)\s+(?:from|of|for)\s+(?:the|our|today\'?s|yesterday\'?s|this)?\s*{EVENT_NOUNS}\b'
    r'|\b(?:provide|send|share|upload|post)\s+(?:the\s+)?(?:recording|notes|minutes|recap|transcript)\b',
    re.IGNORECASE
)

# Idiomatic non-calendar usages of trigger words
IDIOM_PATTERN = re.compile(
    r'\bmeet\s+(?:all\s+|any\s+|the\s+|our\s+|client\s+|their\s+|project\s+|every\s+)*(?:deadline|target|quota|requirements?|budget|criteria|threshold|expectations?|demands?|needs?|specs?|specifications?)\b'
    r'|\b(?:nice|pleased|glad|good)\s+to\s+meet\s+you\b'
    r'|\bmake\s+ends\s+meet\b'
    r'|\bcall\s+it\s+a\s+(?:day|night)\b'
    r'|\bcall\s+it\s+quits\b'
    r'|\b(?:close|good|bad|tough|wake[\s\-]up|roll)\s+call\b'
    r'|\bnature\s+calls\b'
    r'|\bon\s+call\b'
    r'|\bcall\s+of\s+duty\b'
    r'|\bcall\s+out\b'
    r'|\bzoom\s+(?:in|out|lens|feature|level)\b'
    r'|\bcamera\s+zoom\b'
    r'|\b(?:football|soccer|basketball|sports?|cricket|rugby|baseball|both)\s+teams\b'
    r'|\bteams\s+(?:won|lost|played|play|plays|score|scores|scored|drew|face\s+off|playing)\b'
    r'|\b(?:world|first|economy|business|middle|working|upper|top|best\s+in)\s+class\b'
    r'|\bclass\s+action\b'
    r'|\b(?:out\s+of\s+sync|in\s+sync\s+with)\b'
    r'|\bsync\s+(?:error|issue|problem|failed|failure|folder|cloud|audio|video|status|conflict)\b'
    r'|\bcloud\s+sync\b'
    r'|\b(?:covid|blood|paternity|dna|urine|lab|drug|pregnancy)\s+test\b'
    r'|\b(?:unit|integration|regression|load|ab|a/b|smoke|sanity)\s+test\b'
    r'|\b(?:test\s+run|test\s+drive|test\s+tube|acid\s+test)\b'
    r'|\b(?:eye|dental|medical|physical)\s+exam\b'
    r'|\b(?:tight|busy|hectic|packed)\s+schedule\b'
    r'|\b(?:ahead\s+of|behind|on)\s+schedule\b'
    r'|\b(?:bus|train|flight|ferry|airline)\s+schedule\b'
    r'|\b(?:movie|film|book|album|restaurant|product|app|game|yelp|amazon|google)\s+review\b'
    r'|\b(?:leave|write|post)\s+(?:a\s+)?(?:5\s+star\s+)?review\b',
    re.IGNORECASE
)

# Commercial Logistics, Deliveries, and Travel
LOGISTICS_PATTERN = re.compile(
    r'\b(?:order|delivery|package|parcel|shipment|courier|driver|amazon|fedex|ups|dhl|uber|lyft|flight|airline|train|bus)\s+(?:is\s+)?(?:scheduled|arriving|out\s+for\s+delivery|delivered|departing|delayed)\b'
    r'|\b(?:delivery|package|parcel|shipment|flight|train|order)\s+(?:tomorrow|today|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\b',
    re.IGNORECASE
)





