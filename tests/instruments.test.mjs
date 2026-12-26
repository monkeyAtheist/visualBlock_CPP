// Les fonctions de la page qui écrivent les commandes des profils (web/js/instrument-profiles.js), sous
// Node : chaque commande des profils intégrés s'écrit, et son « Formater » se lit ; les paramètres
// refusent ce qui ne leur convient pas ; réglages d'une session, bloc qui convient, recherche.
//
//     node tests/instruments.test.mjs     (lancé par tests/test_instruments.py)
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const {
  parameterText, exampleValue, renderCommand, commandFormat, cppLiteral, linkOf, sessionSettings, openProps, blockFor, consoleMode, matches,
  commandProblem, profileProblem, newProfile, newCommand,
} = await import('../web/js/instrument-profiles.js');
const { parseFormat } = await import('../web/js/formats.js');
const { splitType, typeClass, cppType, isEditable, defaultValue, isUnarrayable, typeLabel } = await import('../web/js/types.js');

const names = ['scpi_generic', 'feeltech_fy6900', 'owon_xdm2041', 'metrix_dox2040'];
const profiles = Object.fromEntries(names.map((n) => [n, JSON.parse(readFileSync(new URL(`../resources/instruments/${n}.json`, import.meta.url), 'utf8'))]));

// Chaque commande s'écrit avec ses valeurs d'exemple ; son « Formater » est un format valable, avec une
// conversion par paramètre cité.
let count = 0;
for (const p of Object.values(profiles)) {
  assert.equal(profileProblem(p), null, p.id);
  for (const c of p.commands) {
    const values = Object.fromEntries(c.parameters.map((x) => [x.name, exampleValue(x)]));
    assert.equal(typeof renderCommand(c, values), 'string', c.id);
    const parsed = parseFormat(commandFormat(c));
    assert.equal(parsed.error, null, c.id);
    assert.equal(parsed.convs.length, (c.template.match(/\{[^{}]+\}/g) || []).length, c.id);
    count++;
  }
}
assert.equal(count, 219);

// Les paramètres.
assert.equal(parameterText({ name: 'f', type: 'integer', format: 'zero_pad_14' }, '1000000000'), '00001000000000');
assert.throws(() => parameterText({ name: 'f', type: 'integer', format: 'zero_pad_14' }, '100000000000000'), /14 chiffres/);
assert.throws(() => parameterText({ name: 'v', type: 'number', min: 0, max: 10 }, '11'), /10 au plus/);
assert.throws(() => parameterText({ name: 'v', type: 'number' }, '1,5'), /point décimal/);
assert.throws(() => parameterText({ name: 'v', type: 'integer' }, '1.5'), /un entier/);
assert.throws(() => parameterText({ name: 'v', type: 'enum', values: ['ON', 'OFF'] }, 'PEUT-ÊTRE'), /valeur non prévue/);
assert.throws(() => parameterText({ name: 'v', type: 'string', pattern: '^[0-9]{2}$' }, '123'), /forme attendue/);
assert.throws(() => parameterText({ name: 'v', type: 'string' }, 'a\nb'), /fin de ligne/);
assert.equal(parameterText({ name: 'b', type: 'boolean' }, 'true'), '1');
assert.equal(parameterText({ name: 'v', type: 'number' }, '2.50'), '2.5');

// Le format d'un « Formater », un littéral C++.
assert.equal(commandFormat({ template: 'C{ch} {v} % \\x', parameters: [{ name: 'ch', type: 'enum' }, { name: 'v', type: 'number' }] }), 'C%s %.15g %% \\\\x');
assert.equal(commandFormat(profiles.feeltech_fy6900.commands.find((c) => c.id === 'ch1_frequency_uhz')), 'WMF%014.0f');
assert.equal(cppLiteral('a\r\n"\\\x01'), '"a\\r\\n\\"\\\\\\001"');

// Réglages d'une session d'après un profil ; bloc et mode de la console d'une commande.
const fy = profiles.feeltech_fy6900;
assert.equal(linkOf(fy), 'serial');
assert.deepEqual(sessionSettings(fy), {
  type: 'serial', port: 5025, baudRate: 115200, dataBits: 8, stopBits: 2, parity: 'none', flowControl: 'none', dtr: true, rts: true,
  timeoutMs: 1500, txTerminator: '\n', rxTerminator: '\n', skipEmpty: true,
});
assert.equal(sessionSettings(profiles.metrix_dox2040).type, 'visa');
assert.equal(sessionSettings(profiles.metrix_dox2040).rxTerminator, '');   // la fin de message de VISA
assert.equal(linkOf(profiles.scpi_generic), '');
assert.equal(sessionSettings(profiles.scpi_generic).rxTerminator, '\n');
assert.deepEqual(openProps(fy), {
  transport: 'serial', resource: '', port: 5025, baud: 115200, bits: 8, stop: 2, parity: 'none', flow: 'none', dtr: true, rts: true,
  timeout: 1500, tx: '\n', rx: '\n', skip: true,
});
const cmd = (id, p = fy) => p.commands.find((c) => c.id === id);
assert.equal(blockFor(cmd('ch1_wave_set')), 'instrument.ack');
assert.equal(blockFor(cmd('model')), 'instrument.query');
assert.equal(blockFor(cmd('reset', profiles.owon_xdm2041)), 'instrument.write');
assert.equal(blockFor(cmd('wave', profiles.metrix_dox2040)), 'instrument.query_block');
assert.equal(consoleMode(cmd('wave', profiles.metrix_dox2040)), 'block');

// La recherche : sans accents ni majuscules, mot par mot.
const owon = profiles.owon_xdm2041;
assert.deepEqual(owon.commands.filter((c) => matches(c, { query: 'TENSION continue' })).map((c) => c.id), ['conf_dcv', 'conf_dcv_range']);
assert.equal(owon.commands.filter((c) => matches(c, { query: 'temperature' })).length, 3);   // « Température RTD », « Unité température »…
assert.equal(fy.commands.filter((c) => matches(c, { verification: 'candidate' })).length, 11);

// Les vérifications de la page.
assert.equal(commandProblem(newCommand()), null);
assert.equal(profileProblem(newProfile()), null);
assert.match(commandProblem({ ...newCommand(), template: 'VOLT {v}' }), /\{v\}, qui n'est pas un paramètre déclaré/);
assert.match(commandProblem({ ...newCommand(), parameters: [{ name: 'v', type: 'number' }] }), /« v » n'apparaît pas/);
assert.match(commandProblem({ ...newCommand(), allowExecution: true }), /ne peut pas être déclarée exécutable/);
assert.match(profileProblem({ ...newProfile(), id: 'Avec Majuscules' }), /Identifiant de profil incorrect/);
assert.match(profileProblem({ ...newProfile(), commands: [newCommand(), newCommand()] }), /deux commandes/);

// Le type « session d'instrument » de l'éditeur.
assert.equal(typeClass('instrument_session'), 't-instrument_session');
assert.equal(cppType('instrument_session'), 'flrt::InstrumentSession');
assert.equal(splitType('instrument_session[]').base, 'unknown');
assert.equal(isUnarrayable('instrument_session'), true);
assert.equal(isEditable('instrument_session'), false);
assert.equal(defaultValue('instrument_session'), null);
assert.equal(typeLabel('instrument_session'), 'session d\'instrument');

console.log('ok');
