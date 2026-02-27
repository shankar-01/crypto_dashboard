let categories = ["technology", "sports", "business"];
let timeData = [];
let traces = {};

categories.forEach(cat => {
    traces[cat] = {
        x: [],
        y: [],
        mode: 'lines+markers',
        name: cat
    };
});

Plotly.newPlot('graph', Object.values(traces), {title: "News Count by Category"});

function fetchData() {
    fetch('/data')
    .then(response => response.json())
    .then(data => {
        timeData.push(data.time);
        categories.forEach(cat => {
            traces[cat].x.push(data.time);
            traces[cat].y.push(data[cat]);
        });
        Plotly.update('graph', Object.values(traces));
    })
    .catch(err => console.log(err));
}

// Fetch data every 15 seconds
setInterval(fetchData, 15000);
fetchData();
