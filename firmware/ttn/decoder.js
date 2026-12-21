// Décodeur « uplink » pour The Things Network.
// Trame de 20 octets : cinq flottants de 4 octets, octet de poids faible en premier.
function decodeUplink(input) {
  if (input.fPort !== 1 || input.bytes.length !== 20) {
    return { errors: ["trame inattendue"] };
  }

  function readFloat(offset) {
    var b = input.bytes;
    var bits = (b[offset + 3] << 24) | (b[offset + 2] << 16) | (b[offset + 1] << 8) | b[offset];
    var sign = bits >>> 31 === 0 ? 1 : -1;
    var exponent = (bits >>> 23) & 0xff;
    var mantissa = exponent === 0 ? (bits & 0x7fffff) << 1 : (bits & 0x7fffff) | 0x800000;
    return Number((sign * mantissa * Math.pow(2, exponent - 150)).toFixed(2));
  }

  return {
    data: {
      temperature1: readFloat(0), // DS18B20, dans la ruche
      masse: readFloat(4), // HX711
      temperature2: readFloat(8), // Si7021, à l'extérieur
      humd: readFloat(12), // Si7021
      lum: readFloat(16), // TSL2591, valeur brute
    },
  };
}

if (typeof module !== "undefined") module.exports = { decodeUplink };
