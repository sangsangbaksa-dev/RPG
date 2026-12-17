// 그림이 아직 없을 때도 페이지가 비어 보이지 않게 한다.
(function () {
  var poster = document.getElementById("poster");
  var art = poster && poster.querySelector("img");
  if (art) {
    var miss = function () { poster.classList.add("no-art"); };
    if (art.complete && art.naturalWidth === 0) miss();
    else art.addEventListener("error", miss);
  }

  // 캐릭터 그림이 있으면 자리표시 테두리 대신 그림을 보인다.
  ["p1", "p2"].forEach(function (id, i) {
    var probe = new Image();
    probe.onload = function () { document.body.classList.add("has-" + id); };
    probe.src = "img/player" + (i + 1) + ".png";
  });
})();
