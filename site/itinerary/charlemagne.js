// Plotting bounds use the year 800 as recorded by the itinerary. For Mainz,
// 1–10 August represents “early August”. The undated Italian stops follow the itinerary
// order from the Mainz assembly to the first dated entry in Rome.
export const itinerary = {
  year: 800,
  window: [4, 38, 21, 54],
  defaultStation: "coronation",
  stations: [
    {
      id: "mainz", place: "Mainz", lon: 8.27, lat: 50.00,
      from: "0800-08-01", to: "0800-08-10", date: "Early August",
      event: "Assembly at Mainz",
      summary: "Charlemagne gathers an assembly and announces his journey to Italy.",
      dating: "The annals give early August. The bar uses 1–10 August to represent that wording.",
      regest: "358b",
    },
    {
      id: "ravenna", place: "Ravenna", lon: 12.20, lat: 44.42,
      from: "0800-08-01", to: "0800-11-23", date: "After Mainz, before 24 November",
      event: "Stay in Ravenna",
      summary: "The annals report a seven-day stay and an order to Pippin to march on Benevento.",
      dating: "The regest gives no calendar date for this stay. The bar spans the window from the Mainz assembly to the day before the recorded arrival in Rome.",
      regest: "369b",
    },
    {
      id: "ancona", place: "Ancona", lon: 13.51, lat: 43.62,
      from: "0800-08-01", to: "0800-11-23", date: "After Ravenna, before 24 November",
      event: "Parting at Ancona",
      summary: "Pippin accompanies Charlemagne as far as Ancona. Charlemagne continues to Rome.",
      dating: "The source gives the order of the stops. Ancona shares Ravenna’s possible date window because neither stop has a calendar date.",
      regest: "369c",
    },
    {
      id: "rome-arrival", place: "Rome", lon: 12.49, lat: 41.90,
      from: "0800-11-24", to: "0800-11-24", date: "24 November",
      event: "Arrival in Rome",
      summary: "Pope Leo III receives Charlemagne in Rome. They proceed to St Peter’s.",
      regest: "369e",
    },
    {
      id: "coronation", place: "Rome", lon: 12.49, lat: 41.90,
      from: "0800-12-25", to: "0800-12-25", date: "25 December",
      event: "Imperial coronation",
      summary: "Pope Leo III crowns Charlemagne in St Peter’s on Christmas Day.",
      regest: "370c",
      object: {
        id: "002759c4-a32b-4151-a002-8c444a4092fc",
        title: "Fotografie der Stanze mit der Krönung Karls des Großen, von Raffael, im Vatikan in Rom",
        institution: "MAK – Museum für angewandte Kunst, Wien",
        date: "1884",
        rights: "Public Domain Mark",
        rightsUrl: "https://creativecommons.org/publicdomain/mark/1.0/",
      },
    },
  ],
};

export function regestUrl(regest) {
  return "https://itinerary-query.de/itinerar-liste/?id=1#:~:text=" +
    encodeURIComponent("RI I n. " + regest);
}
