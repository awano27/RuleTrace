// Fictional booking service. Input is an integer number of minutes.
function cancellationRate(minutesLeft) {
  return minutesLeft > 2880 ? 0 : 15
}

module.exports = { cancellationRate }
