const width = document.getElementById("viz").clientWidth;
const height = document.getElementById("viz").clientHeight;

const svg = d3.select("#viz").append("svg").attr("width", width).attr("height", height);
const gLinks = svg.append("g").attr("class", "links");
const gNodes = svg.append("g").attr("class", "nodes");
const tooltip = d3.select("#tooltip");

d3.json("data/author_network.json").then(({nodes, links}) => {
  const countries = Array.from(new Set(nodes.map(d => d.country))).filter(c => c !== "Other");
  const color = d3.scaleOrdinal().domain(countries).range(d3.schemeTableau10);
  const colorFn = c => (c === "Other" ? "#A9A9A9" : color(c));

  // Legend
  const legend = d3.select("#legendList");
  countries.concat("Other").forEach(c => {
    const li = legend.append("li");
    li.append("span").attr("class", "swatch").style("background", colorFn(c));
    li.append("span").text(c);
  });

  const size = d3.scaleSqrt().domain(d3.extent(nodes, d => d.degree)).range([3, 12]);

  let chargeStr = +document.getElementById("charge").value;
  let collideK = +document.getElementById("collide").value;
  let linkStrength = +document.getElementById("linkStr").value;

  const simulation = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(links).id(d => d.id).strength(linkStrength))
    .force("charge", d3.forceManyBody().strength(chargeStr))
    .force("center", d3.forceCenter(width/2, height/2))
    .force("collide", d3.forceCollide().radius(d => collideK * size(d.degree) + 2));

  const link = gLinks.selectAll("line")
    .data(links)
    .join("line")
    .attr("class", "link");

  const node = gNodes.selectAll("circle")
    .data(nodes)
    .join("circle")
    .attr("class", "node")
    .attr("r", d => size(d.degree))
    .attr("fill", d => colorFn(d.country))
    .call(drag(simulation))
    .on("mouseover", (event, d) => {
      const same = d.raw_country;
      node.classed("dim", n => n.raw_country !== same);
      link.classed("dim", l => !(l.source.raw_country === same && l.target.raw_country === same));
    })
    .on("mouseleave", () => {
      node.classed("dim", false);
      link.classed("dim", false);
    })
    .on("mousemove", (event) => {
      tooltip.style("left", (event.clientX + 12) + "px").style("top", (event.clientY + 12) + "px");
    })
    .on("click", (event, d) => {
      tooltip.style("opacity", 1).html(
        `<strong>${d.name}</strong><br/>Country: ${d.raw_country}<br/>Degree: ${d.degree}`
      );
    });

  svg.on("click", (e) => { if (e.target.tagName === 'svg') tooltip.style("opacity", 0); });

  simulation.on("tick", () => {
    link.attr("x1", d => d.source.x)
        .attr("y1", d => d.source.y)
        .attr("x2", d => d.target.x)
        .attr("y2", d => d.target.y);
    node.attr("cx", d => d.x).attr("cy", d => d.y);
  });

  // Controls
  d3.select("#charge").on("input", function() {
    const v = +this.value; d3.select("#chargeVal").text(v);
    simulation.force("charge").strength(v); simulation.alpha(0.6).restart();
  });
  d3.select("#collide").on("input", function() {
    const v = +this.value; d3.select("#collideVal").text(v.toFixed(1));
    simulation.force("collide", d3.forceCollide().radius(d => v * size(d.degree) + 2));
    simulation.alpha(0.6).restart();
  });
  d3.select("#linkStr").on("input", function() {
    const v = +this.value; d3.select("#linkStrVal").text(v.toFixed(2));
    simulation.force("link").strength(v); simulation.alpha(0.6).restart();
  });
});

function drag(simulation) {
  function dragstarted(event, d) {
    if (!event.active) simulation.alphaTarget(0.3).restart();
    d.fx = d.x; d.fy = d.y;
  }
  function dragged(event, d) { d.fx = event.x; d.fy = event.y; }
  function dragended(event, d) {
    if (!event.active) simulation.alphaTarget(0);
    d.fx = null; d.fy = null;
  }
  return d3.drag().on("start", dragstarted).on("drag", dragged).on("end", dragended);
}
