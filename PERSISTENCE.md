# Muutosten säilyttäminen (persistence)

Yeon käynnistyy aina samasta ISOsta, joten asennetut ohjelmat ja omat tiedostot
katoavat sammutuksessa. Ne säilyvät, kun koneessa on levy, jonka nimiö on
`persistence`. Yeon löytää sen itse, eikä valikosta tarvitse valita mitään.

Sama ohje löytyy Yeonista englanniksi: `yeon cheat persistence`.

## VirtualBoxissa

Testikoneessa "Yeon Test" on valmiina tyhjä 4 Gt:n virtuaalilevy. Omaan koneeseen
lisäät sellaisen kohdasta Settings, Storage. Käynnistä Yeon ja aja komennot.

1. Etsi tyhjä levy. Testikoneessa se on `sda`, koko 4G, eikä sillä ole mitään
   MOUNTPOINTS-sarakkeessa.

       lsblk

2. Valmistele levy. **Tämä tyhjentää levyn kokonaan**, joten tarkista nimi.

       sudo mkfs.ext4 -L persistence /dev/sda

3. Kerro Yeonille, että kaikki tallennetaan.

       sudo mount /dev/sda /mnt
       echo "/ union" | sudo tee /mnt/persistence.conf
       sudo umount /mnt

4. Käynnistä uudelleen.

       sudo reboot

Kirjautumisnäkymässä lukee nyt `Saving  on, changes are kept`.

## Oikealla koneella

Toimi samoin, mutta käytä **toista, tyhjää USB-tikkua**. Laitenimi on silloin
esimerkiksi `/dev/sdb`. Oikeassa koneessa `sda` tai `nvme0n1` on usein tietokoneen
oma levy: jos valitset sen, menetät Windowsin ja kaikki tiedostot. Tunnista tikku
koosta ja irrota muut tikut ensin. Tätä ei ole vielä kokeiltu oikealla koneella.

## Hyvä tietää

- **Ilman tallennettuja muutoksia:** valitse käynnistysvalikosta
  "Start Yeon (safe mode)". Tallennetut muutokset jäävät levylle.
- **Alusta aloittaminen:** aja vaiheet 1–4 uudelleen. Tallennetut muutokset
  poistuvat.
- **Kernel:** tulee aina ISOsta, joten `yeon update` ei päivitä sitä.
- **Salasanat:** levyä ei salata. Kuka tahansa voi lukea tikun sisällön.
