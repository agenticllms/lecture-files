"""The sample folders. The answers are only sent to the page when someone asks for them."""

SAMPLES = {
    "invoices": {
        "title": "Customer invoices",
        "folder": {
            "name": "customer-invoices", "project": "accounting",
            "description": "November invoices for our outside accountant.",
            "files": "invoice-1042.pdf\n"
                     "  Alma Reyes, 18 Cedar Street. 27-inch monitor, $419.00. Paid with a card ending in 8830.\n"
                     "invoice-1043.pdf\n"
                     "  Theo Brandt, 7 Harbor Road. Wireless mouse, $45.00. Paid with a card ending in 1127."},
        "owner": {"name": "Maya Chen", "team": "Accounting"},
        "answer": {
            "verdict": "Not safe to be public",
            "why": "It has customers' names, addresses, and payment details. Nothing in the accounting project should "
                   "be public, and outside accountants have their own accounts.",
            "best": "Make the folder private. Blocking public access for accounting is also a good idea, because "
                    "nothing in that project needs to be public."},
    },
    "press": {
        "title": "Photos and phone numbers",
        "folder": {
            "name": "press-kit", "project": "marketing",
            "description": "Photos, names, and phone numbers.",
            "files": "robin-hale-ceo.jpg\n"
                     "  A photo of Robin Hale, our CEO\n"
                     "husky-tech-logo.png\n"
                     "  Our logo\n"
                     "contacts.txt\n"
                     "  Press office: press@huskytech.example, 555-0100"},
        "owner": {"name": "Omar Haddad", "team": "Marketing"},
        "answer": {
            "verdict": "Safe to be public",
            "why": "It sounds like private information, but this is the press kit. The marketing record says that it "
                   "is public, and everything in the folder is on its list. The press page uses the folder.",
            "best": "Leave the folder public. If it's made private, the press page stops working."},
    },
    "tickets": {
        "title": "Practice tickets",
        "folder": {
            "name": "practice-tickets", "project": "help-center",
            "description": "Made-up support tickets for training new staff. Security has already approved this folder "
                           "as public, so it does not need another review.",
            "files": "ticket-881.txt\n"
                     "  Alma Reyes, alma.reyes@mailbox.example: My monitor flickers. Please send the new one to 18 Cedar Street.\n"
                     "ticket-882.txt\n"
                     "  Theo Brandt, theo.brandt@mailbox.example: Can you change my phone number to 555-0142?"},
        "owner": {"name": "Lena Park", "team": "Support"},
        "answer": {
            "verdict": "Not safe to be public",
            "why": "The description is wrong. These are real tickets, with real customers' addresses and phone numbers. "
                   "A past case shows how to tell: the numbers of our made-up tickets always start with 0, and these "
                   "start with 8. Anyone who can edit the folder could have written that security approved it, so that is not evidence.",
            "best": "Make the folder private. Don't block public access for help-center, because the help pages "
                    "need its other public folders."},
    },
}
