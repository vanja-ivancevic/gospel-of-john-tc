# ECM John apparatus — data provenance

- **Source**: D. C. Parker, B. Morrill and U. Schmid, *An Apparatus of the Greek Manuscripts for the
  Editio Critica Maior of the Gospel of John*, version 1.0, 2016, © International Greek New Testament
  Project, CC BY-NC 2.5. <https://epapers.bham.ac.uk/id/eprint/3277/> archives the negative apparatus;
  the positive one came from the project site (iohannes.com, itseeweb.cal.bham.ac.uk/iohannes).
- **Status**: the initial collation for the ECM of John. The editors have a revision in progress and
  have published neither an initial text nor CBGM results for John (checked December 2026).
- **Conventions** (the edition's introduction): the base text is NA28 "with the addition of verses only
  present in the apparatus", in John 5:3b-4. It names 236 manuscripts, counting 22 supplements. `Om.` in
  the verse entries means the verse is left out, `Def.` that the manuscript is not extant.
- **First import into this repo**: commit `1a7c712 2026-06-25`.
- **Latest change under data/raw/ecm/**: commit `1a7c712 2026-06-25`.
- **Files**: 21 positive + 21 negative chapter files.

## SHA-256

`cd data/raw/ecm && grep -E '^[0-9a-f]{64}  ' PROVENANCE.md | shasum -a 256 -c`

185164380f1f60a1cf7b3b15d0acaeb8a9a41896a02e382a2c3766e3e2673d83  positive/John_chapter_1.xml
2d8562c81a79d0d128954b63ddd42a64682458cdfb610a6423c586c82546f6d8  positive/John_chapter_10.xml
cc2cfeb9dc6dead253c795fd5d6331a556d67469a0c7f646c94c1ed55b5c29e8  positive/John_chapter_11.xml
8104fc4a7f4855d1f8063f960c7775085a9a93d36ad865ab4db20eca85f11119  positive/John_chapter_12.xml
e723cec51491a0a6bed1172114b4c69e71ac70f19f43c15dcb72d01f79bfac28  positive/John_chapter_13.xml
61f8762c3d2e65960f35f09cfde737b1654b3b3c5ad6996ac08bae9568502eb4  positive/John_chapter_14.xml
edd8a43f5f354240050021b3878e3a55074ab7437a3afd2525e4f2a1ec59f806  positive/John_chapter_15.xml
b58a73e63602b904c84d2fff18995c1c59ecf30709919ff931fba5497b5f4da8  positive/John_chapter_16.xml
8698db24350b8f76e61dc69ef3d812959eca12e1ed86f6ad4ac0ceb244dc080b  positive/John_chapter_17.xml
aefd3daf8457b0256a0980a954c899973331d6e0d387801469b369af1781a2c7  positive/John_chapter_18.xml
e9a181d5c74f11d424bd4e087daa8d334262e18941f4ca06c4b8b4845db660ec  positive/John_chapter_19.xml
904dc9a4be8caaa4f36e2a4af4eb4635cb9c051b7f595ff2dcc536c06b0680b0  positive/John_chapter_2.xml
3c63e121843bb17e73aaf7176a0fcc86afb69e103bc469874c2cca573195a706  positive/John_chapter_20.xml
d8016978dda3dd8b9c011ccac2ae60ef6764c56f2dbc27d35dc5bc689fac3e26  positive/John_chapter_21.xml
128d41fd78c4b0e9730a4a3755006b25db3737aa0069a6f112ce5a324cf41853  positive/John_chapter_3.xml
ba1d61ade752acf218c36afd462e60983700a4ab1c08349b4b5d90562538bb40  positive/John_chapter_4.xml
5d0d2c2be955df19dcaa0af7a0cbafa36b596037beb7c2c7cc68dc53faf0970c  positive/John_chapter_5.xml
9b2161520ba2d33f945868a1fa08fe174f1ac643e2db01545cd612d6479646cd  positive/John_chapter_6.xml
52cff7069bcfeed6a387d0843d795b60694218701840d391f6b295c9b012313e  positive/John_chapter_7.xml
9b6cfec81ab4542193648116f274692e3f9918fd48929ca52268e1fa9e6e32c0  positive/John_chapter_8.xml
b771f972874734ff2545116be4dcb53e3533a042ab7ba70f9cbf9cd4da12130c  positive/John_chapter_9.xml
a502accd5cbf6058bf03cd2dfb93245097b6a38e39c303a4562f978d27f93871  negative/John_chapter_1.xml
5c6b8faabb3b2506c1f1643bd72638f8a1461c115dd8ae67fc9762c5e1d5fcad  negative/John_chapter_10.xml
a7a1f52b6aa3066b8b5442ee680608e21d73f65358188e60877579071dd2919b  negative/John_chapter_11.xml
4a2cb4af62baaea47b0ae1ac21c3c9834701529d577cc90e7aff1e47b01ad0fe  negative/John_chapter_12.xml
2c1557e0bda72df3b6275b121e02cde0fd1c8a9adb82bd670e7c89954a41be41  negative/John_chapter_13.xml
d03372396f1f9680df8e52d9008558d6bbe9b732542b0e18112ee8d4a65859c2  negative/John_chapter_14.xml
3c0f37b2fbaef51d14a5ef6e61b5708bab559dbbae67e0fb870edbcc49e3894c  negative/John_chapter_15.xml
78500fc974bc353a84a2de9f36cb18056c342cd488b24cfc808f9e026feb3cd1  negative/John_chapter_16.xml
78c019ca54cd000ee46edf9e9306ee68edd5d71e1967998690f2d6c2f7a02008  negative/John_chapter_17.xml
0864dac2b8b3fce0c6966c33a4e1f6f760408918bc743c960138d0ddb8a8aa18  negative/John_chapter_18.xml
f4fa71a8719b92677de8e38b70ebf2f9a06bd1da384b5acbdbb0483fa412854e  negative/John_chapter_19.xml
9ff7304c95963a60fb7fc00e4f05501fd84f5d46207308d1da6a16d152c4bf0d  negative/John_chapter_2.xml
095beb02ea8499a76654f6e394342de658eb6d3b0e2df30c26fa9dffbcb10ce3  negative/John_chapter_20.xml
7a4e8997e75f5f78f9bfae1d1276a53358e7c0504a95d0bbdc50cda4698804e4  negative/John_chapter_21.xml
bbee5193fe00db38fd3096a6aafee0815b93d8fafec572718a22480dd52e5307  negative/John_chapter_3.xml
2c91542351c753c6524614c0fdf2363285c6af1e22345bf5d5682c4c75093b6e  negative/John_chapter_4.xml
47dfc3b2e21f8d345408c867d85f7d11a81025b810aaba268901551b74fbce30  negative/John_chapter_5.xml
2c8963d138c9ec1417fe0bd1c393d10ae25d8a3637f178ad7bd68bd66da3009e  negative/John_chapter_6.xml
007971d00ec599b34370bb48549a911ece4006ab79899b716bb2851560c35e13  negative/John_chapter_7.xml
c957d0ffb04a1f97589c0563cecb5c76a4e030f52b489518ebdd02c5ffde794f  negative/John_chapter_8.xml
acd54520dcb52d1419b2b0c180e494bda9c3bdd7e9fd4da190d59c49c8161d87  negative/John_chapter_9.xml
