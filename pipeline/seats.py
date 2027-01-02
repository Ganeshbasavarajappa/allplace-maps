"""Constituencies that are sets of whole districts: the lists from which pipeline/world.py puts them together. The names are those of the outlines (geoBoundaries)."""

# Indonesia: the 84 constituencies (dapil) of the House of Representatives, each a set of regencies and cities, as law 7/2017 with its change of 2022 and regulation
# 6/2023 of the election commission (KPU) list them. Mamuju Utara is called Pasangkayu today, Maluku Tenggara Barat is Kepulauan Tanimbar, Toba Samosir is Toba.
INDONESIA = """
Aceh I: Kota Banda Aceh, Kota Sabang, Aceh Besar, Pidie, Pidie Jaya, Simeulue, Aceh Singkil, Kota Subulussalam, Aceh Selatan, Aceh Tenggara, Aceh Barat Daya, Gayo Lues, Nagan Raya, Aceh Barat, Aceh Jaya
Aceh II: Bireuen, Aceh Tengah, Bener Meriah, Aceh Utara, Kota Lhokseumawe, Aceh Timur, Kota Langsa, Aceh Tamiang
Sumatera Utara I: Kota Medan, Deli Serdang, Serdang Bedagai, Kota Tebing Tinggi
Sumatera Utara II: Labuhan Batu, Labuhan Batu Selatan, Labuhan Batu Utara, Tapanuli Selatan, Kota Padangsidimpuan, Mandailing Natal, Nias, Nias Selatan, Nias Utara, Nias Barat, Kota Gunungsitoli, Tapanuli Tengah, Kota Sibolga, Tapanuli Utara, Humbang Hasundutan, Toba Samosir, Samosir, Padang Lawas, Padang Lawas Utara
Sumatera Utara III: Langkat, Karo, Simalungun, Asahan, Dairi, Batu Bara, Pakpak Bharat, Kota Pematang Siantar, Kota Binjai, Kota Tanjung Balai
Sumatera Barat I: Kepulauan Mentawai, Pesisir Selatan, Solok, Kota Solok, Solok Selatan, Sijunjung, Kota Sawah Lunto, Dharmasraya, Tanah Datar, Kota Padang Panjang, Kota Padang
Sumatera Barat II: Pasaman, Pasaman Barat, Lima Puluh Kota, Kota Payakumbuh, Agam, Kota Bukittinggi, Padang Pariaman, Kota Pariaman
Riau I: Kota Pekanbaru, Siak, Bengkalis, Kepulauan Meranti, Kota Dumai, Rokan Hulu, Rokan Hilir
Riau II: Kampar, Pelalawan, Kuantan Singingi, Indragiri Hulu, Indragiri Hilir
Jambi: Kerinci, Merangin, Sarolangun, Batang Hari, Muaro Jambi, Tanjung Jabung Timur, Tanjung Jabung Barat, Tebo, Bungo, Kota Jambi, Kota Sungai Penuh
Sumatera Selatan I: Kota Palembang, Banyu Asin, Musi Banyuasin, Musi Rawas, Musi Rawas Utara, Kota Lubuklinggau
Sumatera Selatan II: Ogan Komering Ilir, Ogan Ilir, Kota Prabumulih, Muara Enim, Penukal Abab Lematang Ilir, Lahat, Empat Lawang, Kota Pagar Alam, Ogan Komering Ulu, Ogan Komering Ulu Selatan, Ogan Komering Ulu Timur
Bengkulu: Bengkulu Selatan, Rejang Lebong, Bengkulu Utara, Kaur, Seluma, Mukomuko, Lebong, Kepahiang, Bengkulu Tengah, Kota Bengkulu
Lampung I: Lampung Barat, Pesisir Barat, Tanggamus, Pringsewu, Pesawaran, Lampung Selatan, Kota Bandar Lampung, Kota Metro
Lampung II: Way Kanan, Lampung Utara, Tulangbawang, Tulang Bawang Barat, Mesuji, Lampung Tengah, Lampung Timur
Kepulauan Bangka Belitung: Bangka, Belitung, Bangka Barat, Bangka Tengah, Bangka Selatan, Belitung Timur, Kota Pangkal Pinang
Kepulauan Riau: Karimun, Bintan, Natuna, Lingga, Kepulauan Anambas, Kota Batam, Kota Tanjung Pinang
DKI Jakarta I: Kota Jakarta Timur
DKI Jakarta II: Kota Jakarta Pusat, Kota Jakarta Selatan
DKI Jakarta III: Kota Jakarta Barat, Kota Jakarta Utara, Kepulauan Seribu
Jawa Barat I: Kota Bandung, Kota Cimahi
Jawa Barat II: Bandung, Bandung Barat
Jawa Barat III: Cianjur, Kota Bogor
Jawa Barat IV: Sukabumi, Kota Sukabumi
Jawa Barat V: Bogor
Jawa Barat VI: Kota Depok, Kota Bekasi
Jawa Barat VII: Bekasi, Karawang, Purwakarta
Jawa Barat VIII: Cirebon, Kota Cirebon, Indramayu
Jawa Barat IX: Subang, Majalengka, Sumedang
Jawa Barat X: Kuningan, Ciamis, Kota Banjar, Pangandaran
Jawa Barat XI: Garut, Tasikmalaya, Kota Tasikmalaya
Jawa Tengah I: Semarang, Kota Semarang, Kendal, Kota Salatiga
Jawa Tengah II: Kudus, Jepara, Demak
Jawa Tengah III: Grobogan, Blora, Rembang, Pati
Jawa Tengah IV: Wonogiri, Karanganyar, Sragen
Jawa Tengah V: Boyolali, Klaten, Sukoharjo, Kota Surakarta
Jawa Tengah VI: Purworejo, Magelang, Kota Magelang, Wonosobo, Temanggung
Jawa Tengah VII: Purbalingga, Banjarnegara, Kebumen
Jawa Tengah VIII: Cilacap, Banyumas
Jawa Tengah IX: Tegal, Kota Tegal, Brebes
Jawa Tengah X: Batang, Pekalongan, Kota Pekalongan, Pemalang
Daerah Istimewa Yogyakarta: Kulon Progo, Bantul, Gunung Kidul, Sleman, Kota Yogyakarta
Jawa Timur I: Kota Surabaya, Sidoarjo
Jawa Timur II: Pasuruan, Kota Pasuruan, Probolinggo, Kota Probolinggo
Jawa Timur III: Bondowoso, Situbondo, Banyuwangi
Jawa Timur IV: Jember, Lumajang
Jawa Timur V: Malang, Kota Malang, Kota Batu
Jawa Timur VI: Tulungagung, Kediri, Kota Kediri, Blitar, Kota Blitar
Jawa Timur VII: Pacitan, Ponorogo, Trenggalek, Magetan, Ngawi
Jawa Timur VIII: Jombang, Mojokerto, Kota Mojokerto, Nganjuk, Madiun, Kota Madiun
Jawa Timur IX: Bojonegoro, Tuban
Jawa Timur X: Lamongan, Gresik
Jawa Timur XI: Bangkalan, Sampang, Pamekasan, Sumenep
Banten I: Pandeglang, Lebak
Banten II: Serang, Kota Serang, Kota Cilegon
Banten III: Tangerang, Kota Tangerang, Kota Tangerang Selatan
Bali: Jembrana, Tabanan, Badung, Gianyar, Klungkung, Bangli, Karang Asem, Buleleng, Kota Denpasar
Nusa Tenggara Barat I: Sumbawa, Sumbawa Barat, Dompu, Bima, Kota Bima
Nusa Tenggara Barat II: Lombok Barat, Lombok Tengah, Lombok Timur, Lombok Utara, Kota Mataram
Nusa Tenggara Timur I: Alor, Lembata, Flores Timur, Sikka, Ende, Nagekeo, Ngada, Manggarai, Manggarai Timur, Manggarai Barat
Nusa Tenggara Timur II: Kupang, Kota Kupang, Timor Tengah Selatan, Timor Tengah Utara, Belu, Malaka, Rote Ndao, Sabu Raijua, Sumba Timur, Sumba Barat, Sumba Tengah, Sumba Barat Daya
Kalimantan Barat I: Sambas, Bengkayang, Kota Singkawang, Landak, Mempawah, Kubu Raya, Kota Pontianak, Ketapang, Kayong Utara
Kalimantan Barat II: Sanggau, Sekadau, Sintang, Melawi, Kapuas Hulu
Kalimantan Tengah: Kotawaringin Barat, Kotawaringin Timur, Kapuas, Barito Selatan, Barito Utara, Sukamara, Lamandau, Seruyan, Katingan, Pulang Pisau, Gunung Mas, Barito Timur, Murung Raya, Kota Palangka Raya
Kalimantan Selatan I: Banjar, Barito Kuala, Tapin, Hulu Sungai Selatan, Hulu Sungai Tengah, Hulu Sungai Utara, Balangan, Tabalong
Kalimantan Selatan II: Kota Banjarmasin, Kota Banjar Baru, Tanah Laut, Tanah Bumbu, Kota Baru
Kalimantan Timur: Paser, Kutai Barat, Kutai Kartanegara, Kutai Timur, Berau, Penajam Paser Utara, Mahakam Hulu, Kota Balikpapan, Kota Samarinda, Kota Bontang
Kalimantan Utara: Bulungan, Malinau, Nunukan, Tana Tidung, Kota Tarakan
Sulawesi Utara: Bolaang Mongondow, Minahasa, Kepulauan Sangihe, Kepulauan Talaud, Minahasa Selatan, Minahasa Utara, Bolaang Mongondow Utara, Siau Tagulandang Biaro, Minahasa Tenggara, Bolaang Mongondow Selatan, Bolaang Mongondow Timur, Kota Manado, Kota Bitung, Kota Tomohon, Kota Kotamobagu
Sulawesi Tengah: Banggai, Poso, Donggala, Toli-Toli, Buol, Morowali, Banggai Kepulauan, Parigi Moutong, Tojo Una-Una, Sigi, Banggai Laut, Morowali Utara, Kota Palu
Sulawesi Selatan I: Kota Makassar, Gowa, Takalar, Jeneponto, Bantaeng, Kepulauan Selayar
Sulawesi Selatan II: Bulukumba, Sinjai, Bone, Maros, Pangkajene Dan Kepulauan, Barru, Soppeng, Wajo, Kota Parepare
Sulawesi Selatan III: Sidenreng Rappang, Enrekang, Luwu, Luwu Utara, Luwu Timur, Kota Palopo, Tana Toraja, Toraja Utara, Pinrang
Sulawesi Tenggara: Kolaka, Konawe, Muna, Buton, Konawe Selatan, Bombana, Wakatobi, Kolaka Utara, Konawe Utara, Buton Utara, Kolaka Timur, Konawe Kepulauan, Muna Barat, Buton Tengah, Buton Selatan, Kota Kendari, Kota Baubau
Gorontalo: Gorontalo, Boalemo, Bone Bolango, Pohuwato, Gorontalo Utara, Kota Gorontalo
Sulawesi Barat: Mamuju, Mamuju Utara, Mamuju Tengah, Majene, Polewali Mandar, Mamasa
Maluku: Maluku Tengah, Maluku Tenggara, Maluku Tenggara Barat, Buru, Seram Bagian Timur, Seram Bagian Barat, Kepulauan Aru, Maluku Barat Daya, Buru Selatan, Kota Ambon, Kota Tual
Maluku Utara: Halmahera Barat, Halmahera Tengah, Halmahera Utara, Halmahera Selatan, Kepulauan Sula, Halmahera Timur, Pulau Morotai, Pulau Taliabu, Kota Ternate, Kota Tidore Kepulauan
Papua: Jayapura, Kota Jayapura, Keerom, Sarmi, Mamberamo Raya, Kepulauan Yapen, Waropen, Biak Numfor, Supiori
Papua Barat: Manokwari, Manokwari Selatan, Pegunungan Arfak, Teluk Bintuni, Teluk Wondama, Fakfak, Kaimana
Papua Selatan: Merauke, Boven Digoel, Mappi, Asmat
Papua Tengah: Nabire, Paniai, Mimika, Dogiyai, Deiyai, Intan Jaya, Puncak, Puncak Jaya
Papua Pegunungan: Jayawijaya, Pegunungan Bintang, Yahukimo, Tolikara, Mamberamo Tengah, Yalimo, Lanny Jaya, Nduga
Papua Barat Daya: Kota Sorong, Sorong, Sorong Selatan, Raja Ampat, Maybrat, Tambrauw
"""

# Nigeria: the 360 federal constituencies of the House of Representatives, each a set of local government areas, as the electoral commission (INEC) lists them. Most are
# called by their areas. Five areas have two constituencies each, with a line between them that no open map has: they stand here as one.
NIGERIA = """
Abia: Aba North+Aba South; Arochukwu+Ohafia; Bende; Ikwuano+Umuahia North+Umuahia South; Isiala-Ngwa North+Isiala-Ngwa South; Isuikwuato+Umu-Nneochi; Obi Ngwa/Osisioma Ngwa/Ugwunagbo=Obi Nwga+Osisioma Ngwa+Ugwunagbo; Ukwa East+Ukwa West
Adamawa: Demsa+Numan+Lamurde; Fufore+Song; Guyuk+Shelleng; Hong+Gombi; Jada+Ganye+Mayo-Belwa+Toungo; Michika+Madagali; Mubi North+Mubi South+Maiha; Yola North+Yola South+Girei
Akwa Ibom: Abak+Etim Ekpo+Ika; Eket+Esit Eket+Onna+Ibeno; Etinan+Nsit Ibom+Nsit Ubium; Ikono+Ini; Ikot Abasi+Mkpat Enin+Eastern Obolo; Ikot Ekpene+Essien Udim+Obot Akara; Itu+Ibiono Ibom; Oron+Mbo+Okobo+Urue Offong/Oruko+Udung Uko; Ukanafun+Oruk Anam; Uyo+Uruan+Nsit Atai+Ibesikpo Asutan
Anambra: Aguata; Anambra East+Anambra West; Anaocha+Njikoka+Dunukofia; Awka North+Awka South; Idemili North+Idemili South; Ihiala; Nnewi North+Nnewi South+Ekwusigo; Ogbaru; Onitsha North+Onitsha South; Orumba North+Orumba South; Oyi+Ayamelum
Bauchi: Alkaleri+Kirfi; Bauchi; Bogoro+Dass+Tafawa-Balewa; Darazo+Ganjuwa; Gamawa; Jama'are/Itas/Gadau=Jama'Are+Itas/Gadau; Katagum; Misau+Dambam; Ningi+Warji; Shira+Giade; Toro; Zaki
Bayelsa: Brass+Nembe; Ogbia; Sagbama+Ekeremor; Southern Ijaw; Yenagoa/Kolokuma/Opokuma=Yenegoa+Kolokuma/Opokuma
Benue: Ado+Ogbadibo+Okpokwu; Apa+Agatu; Buruku; Gboko+Tarka; Gwer East+Gwer West; Katsina-Ala+Ukum+Logo; Kwande+Ushongo; Makurdi+Guma; Oju+Obi; Otukpo/Ohimini=Oturkpo+Ohimini; Vandeikya+Konshisha
Borno: Askira Uba+Hawul; Bama+Ngala+Kala Balge; Biu+Bayo+Shani+Kwaya Kusar; Damboa+Gwoza+Chibok; Dikwa+Mafa+Konduga; Jere; Kaga+Gubio+Magumeri; Kukawa+Mobbar+Abadam+Guzamala; Maiduguri (Metropolitan)=Maiduguri; Monguno+Marte+Nganzai
Cross River: Akamkpa+Biase; Akpabuyo+Bakassi+Calabar South; Bekwarra+Obudu+Obanliku; Calabar Municipal+Odukpani; Ikom+Boki; Obubra+Etung; Ogoja+Yala; Yakurr+Abi
Delta: Aniocha North+Aniocha South+Oshimili North+Oshimili South; Bomadi+Patani; Burutu; Ethiope East+Ethiope West; Ika North East+Ika South; Isoko North+Isoko South; Ndokwa East+Ndokwa West+Ukwuani; Okpe+Sapele+Uvwie; Ughelli North+Ughelli South+Udu; Warri=Warri North+Warri South+Warri South-West
Ebonyi: Abakaliki+Izzi; Afikpo North+Afikpo South; Ezza North+Ishielu; Ikwo+Ezza South; Ivo+Ohaozara+Onicha; Ohaukwu+Ebonyi
Edo: Akoko-Edo; Egor+Ikpoba-Okha; Esan Central/Esan West/Igueben=Esan Central+Esan West+Iguegben; Esan North-East+Esan South-East; Etsako Central+Etsako East+Etsako West; Oredo; Orhionmwon+Uhunmwonde; Ovia South-West+Ovia North-East; Owan West+Owan East
Ekiti: Ado-Ekiti+Irepodun/Ifelodun; Ekiti South-West+Ikere+Ise/Orun; Emure+Gbonyin+Ekiti East; Ido-Osi+Moba+Ilejemeje; Ijero+Ekiti West+Efon; Ikole+Oye
Enugu: Aninri+Awgu+Oji-River; Enugu East+Isi-Uzo; Enugu North+Enugu South; Ezeagu+Udi; Igbo-Etiti+Uzo-Uwani; Nkanu East+Nkanu West; Nsukka+Igbo-Eze-South; Udenu+Igbo-Eze North
Federal Capital Territory: Abuja Municipal/Bwari=Municipal Area Council+Bwari; Kuje+Abaji+Gwagwalada+Kwali
Gombe: Akko; Balanga+Billiri; Dukku+Nafada; Gombe+Kwami+Funakaye; Kaltungo/Shongom=Kaltungo+Shomgom; Yamaltu/Deba
Imo: Aboh-Mbaise+Ngor-Okpala; Ahiazu-Mbaise+Ezinihitte; Ehime-Mbano+Ihitte/Uboma+Obowo; Ideato North+Ideato South; Isiala Mbano+Okigwe+Onuimo; Isu+Njaba+Nkwerre+Nwangele; Mbaitoli/Ikeduru=Mbatoli+Ikeduru; Oguta+Ohaji/Egbema+Oru West; Orlu+Oru East+Orsu; Owerri Municipal+Owerri North+Owerri West
Jigawa: Babura+Garki; Birnin Kudu+Buji; Birniwa/Guri/Kiri Kasama=Biriniwa+Guri+Kiri Kasama; Dutse+Kiyawa; Gumel+Maigatari+Sule Tankarkar+Gagarawa; Gwaram; Hadejia+Kafin Hausa+Auyo; Kazaure+Roni+Gwiwa+Yankwashi; Malam Madori+Kaugama; Miga+Jahun; Ringim+Taura
Kaduna: Birnin Gwari+Giwa; Chikun+Kajuru; Igabi; Ikara+Kubau; Jema'a/Sanga=Jema'A+Sanga; Kachia+Kagarko; Kaduna North; Kaduna South; Kaura; Kauru; Lere; Makarfi+Kudan; Sabon Gari; Soba; Zangon Kataf+Jaba; Zaria
Kano: Albasu+Gaya+Ajingi; Bagwai+Shanono; Bebeji+Kiru; Bichi; Dala; Dambatta+Makoda; Dawakin Kudu+Warawa; Dawakin Tofa+Tofa+Rimin Gado; Fagge; Gezawa+Gabasawa; Gwale; Gwarzo+Kabo; Kano Municipal; Karaye+Rogo; Kumbotso; Kura+Madobi+Garun Malam; Minjibir+Ungogo; Nassarawa; Rano+Bunkure+Kibiya; Sumaila+Takai; Tarauni; Tsanyawa+Kunchi; Tudun Wada+Doguwa; Wudil+Garko
Katsina: Bakori+Danja; Baure+Zango; Daura+Sandamu+Mai'Adua; Dutsin Ma+Kurfi; Funtua+Dandume; Kaita+Jibia; Kankara+Sabuwa+Faskari; Kankia+Ingawa+Kusada; Katsina Central=Katsina; Malumfashi+Kafur; Mani+Bindawa; Mashi+Dutsi; Musawa+Matazu; Rimi+Charanchi+Batagarawa; Safana+Dan Musa+Batsari
Kebbi: Arewa/Dandi=Arewa Dandi+Dandi; Argungu+Augie; Bagudo/Suru=Bagudu+Suru; Birnin Kebbi+Kalgo+Bunza; Gwandu/Aliero/Jega=Gwandu+Aleiro+Jega; Maiyama+Koko-Besse; Yauri+Shanga+Ngaski; Zuru+Fakai+Sakaba+Wasagu-Danko
Kogi: Adavi+Okehi; Ajaokuta; Ankpa+Omala+Olamaboro; Dekina+Bassa; Idah+Ibaji+Igalamela-Odolu+Ofu; Kabba/Bunu+Ijumu; Lokoja+Kogi; Okene+Ogori/Magongo; Yagba East+Yagba West+Mopa-Muro
Kwara: Asa+Ilorin West; Baruten+Kaiama; Edu+Moro+Pategi; Ekiti+Isin+Irepodun+Oke Ero; Ilorin East+Ilorin South; Offa+Oyun+Ifelodun
Lagos: Agege; Ajeromi/Ifelodun; Alimosho; Amuwo Odofin; Apapa; Badagry; Epe; Eti Osa; Ibeju Lekki; Ifako/Ijaiye=Ifako/Ijaye; Ikeja; Ikorodu; Kosofe; Lagos Island I and II=Lagos Island; Lagos Mainland; Mushin I and II=Mushin; Ojo; Oshodi-Isolo I and II=Oshodi/Isolo; Shomolu; Surulere I and II=Surulere
Nasarawa: Akwanga/Nasarawa Eggon/Wamba=Akwanga+Nasarawa Egon+Wamba; Awe+Doma+Keana; Karu+Keffi+Kokona; Lafia+Obi; Nasarawa+Toto
Niger: Agaie+Lapai; Agwara+Borgu; Bida+Gbako+Katcha; Bosso+Paikoro; Chanchaga; Gurara+Suleja+Tafa; Kontagora+Wushishi+Mariga+Mashegu; Lavun+Mokwa+Edati; Magama+Rijau; Shiroro+Rafi+Munya
Ogun: Abeokuta North+Obafemi Owode+Odeda; Abeokuta South; Ado Odo/Ota; Yewa South+Ipokia; Ifo+Ewekoro; Ijebu East+Ijebu North+Ogun Waterside; Ijebu North East+Ijebu Ode+Odogbolu; Ikenne+Shagamu+Remo North; Imeko Afon+Yewa North
Ondo: Akoko North East+Akoko North West; Akoko South West+Akoko South East; Akure North+Akure South; Ese Odo+Ilaje; Idanre+Ifedore; Ile Oluji/Okeigbo+Odigbo; Okitipupa+Irele; Ondo East+Ondo West; Owo+Ose
Osun: Atakunmosa East+Atakunmosa West+Ilesha East+Ilesha West; Ayedade+Irewole+Isokan; Ayedire+Iwo+Ola Oluwa; Boluwaduro+Ifedayo+Ila; Ede North+Ede South+Egbedore+Ejigbo; Ife Central+Ife East+Ife North+Ife South; Irepodun+Olorunda+Osogbo+Orolu; Obokun+Oriade; Odo Otin+Ifelodun+Boripe
Oyo: Afijio+Atiba+Oyo East+Oyo West; Atisbo+Saki East+Saki West; Ibadan North; Ibadan North West+Ibadan South West; Ibadan North East+Ibadan South East; Ibarapa Central+Ibarapa North; Ibarapa East+Ido; Irepo+Olorunsogo+Orelope; Iseyin+Kajola+Iwajowa+Itesiwaju; Lagelu+Akinyele; Ogbomosho North+Ogbomosho South+Ori Ire; Ogo Oluwa+Surulere; Oluyole; Ona Ara+Egbeda
Plateau: Barkin Ladi+Riyom; Bassa+Jos North; Jos South+Jos East; Langtang South+Langtang North; Mangu+Bokkos; Mikang/Qua'an Pan/Shendam=Mikang+Qua'An Pan+Shendam; Pankshin+Kanke+Kanam; Wase
Rivers: Abua/Odual+Ahoada East; Ahoada West+Ogba/Egbema/Ndoni; Akuku Toru+Asari-Toru; Andoni+Opobo/Nkoro; Degema+Bonny; Etche/Omuma=Etche+Omumma; Ikwerre/Emohua=Ikwerre+Emuoha; Khana+Gokana; Obio/Akpor; Okrika+Ogu Bolo; Port Harcourt I and II=Port-Harcourt; Tai+Eleme+Oyigbo
Sokoto: Binji+Silame; Bodinga+Dange Shuni+Tureta; Goronyo+Gada; Gudu+Tangaza; Gwadabawa+Illela; Kebbe+Tambuwal; Kware+Wamakko; Sabon Birni+Isa; Shagari+Yabo; Sokoto North+Sokoto South; Wurno+Rabah
Taraba: Bali+Gassol; Donga/Ussa/Takum/Special Area=Donga+Ussa+Takum; Gashaka+Kurmi+Sardauna; Ibi+Wukari; Jalingo+Yorro+Zing; Lau+Karim Lamido+Ardo-Kola
Yobe: Bade+Jakusko; Bursari+Geidam+Yunusari; Damaturu+Gujba+Gulani+Tarmuwa; Fika+Fune; Machina+Nguru+Karasuwa+Yusufari; Nangere+Potiskum
Zamfara: Anka+Talata Mafara; Bakura+Maradun; Bungudu+Maru; Gummi+Bukkuyum; Gusau+Tsafe; Kaura Namoda+Birnin Magaji-Kiyaw; Shinkafi+Zurmi
"""
