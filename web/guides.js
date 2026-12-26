/* Permission to visit hills, forests and pilgrim places. Rules change: every entry links to the official site, and the
   sheet tells people to check there. Checked December 2026; keep the date right when editing. */
window.GUIDE = {
  checked: 'December 2026',
  trek: {   // state (norm()ed name) -> how treks and forest visits are permitted
    karnataka: { text: 'Forest treks need a ticket booked in advance on Aranya Vihaara, and a certified nature guide goes with every group. Carry the ID used for booking.', url: 'https://aranyavihaara.karnataka.gov.in/', site: 'Aranya Vihaara, Karnataka Forest Department' },
    tamilnadu: { text: 'Forest treks are booked online on Trek Tamil Nadu, the state’s own service.', url: 'https://trektamilnadu.com/', site: 'Trek Tamil Nadu' },
    kerala: { text: 'Treks in reserve forests and sanctuaries need a Forest Department pass. Some, such as Agasthyakoodam, open only for a short season and are booked online.', url: 'https://serviceonline.gov.in/trekking', site: 'Kerala Forest Department trek booking' },
    uttarakhand: { text: 'Climbing the listed peaks needs a permit through the state’s Uttarakhand Mountaineering Permission System (UMPS). For treks in forests and national parks, ask the Forest Department for the area.' },
    ladakh: { text: 'Indian visitors no longer need an Inner Line Permit for places such as Nubra, Pangong and Tso Moriri, but pay an environment fee online and carry the receipt. Foreign visitors need a Protected Area Permit there. Some places close to the border stay off limits: ask in Leh.', url: 'https://www.lahdclehpermit.in/', site: 'LAHDC Leh permits and fees' },
    sikkim: { text: 'Areas near the border and high-altitude treks need a permit, arranged through the state tourism department or a registered agency.' },
  },
  entry: {   // Inner Line Permit: Indian citizens from other states need it to enter the state at all
    arunachalpradesh: ['https://eilp.arunachal.gov.in/', 'Arunachal Pradesh e-ILP'], nagaland: ['https://ilp.nagaland.gov.in/', 'Nagaland ILP'],
    mizoram: ['https://ilp.mizoram.gov.in/', 'Mizoram ILP'], manipur: ['https://manipurilponline.mn.gov.in/', 'Manipur ILP'],
  },
  special: [{ name: /^sabarimala/i, text: 'Pilgrims book a time in the Travancore Devaswom Board’s Virtual-Q before going, and show the pass on the way. The temple opens only on certain days: check them first. The last part, from Pamba, is on foot.', url: 'https://sabarimalaonline.org/', site: 'Sabarimala Virtual-Q (Travancore Devaswom Board)' }],
};
