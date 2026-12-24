'use strict';
'require view';
'require form';
'require fs';
'require poll';

function statusText(data) {
	if (!data) return 'Пока нет событий. Переведите тумблер в другое положение.';
	var p = data.trim().split('\n');
	var position = { pressed: 'Положение 1 (pressed)', released: 'Положение 2 (released)', unknown: 'Положение неизвестно' }[p[0]];
	var result = {
		disabled: 'Привязка выключена',
		boot: 'При загрузке действие Wi-Fi не применяется',
		boot_enabled: 'Включён автозапуск Forkop (служба запускается штатно)',
		unreadable: 'Не удалось прочитать положение при загрузке; настройки не менялись',
		conflict: 'Обнаружен другой обработчик BTN_0',
		missing: 'Выбранная служба отсутствует',
		start: 'Команда включения выполнена',
		stop: 'Команда выключения выполнена',
		lock_error: 'Не удалось получить блокировку обработчика',
		error: 'Не удалось выполнить команду, проверьте системный журнал'
	}[p[1]];
	var action = { forkop: 'Forkop', wifi: 'Wi-Fi' }[p[2]];
	return [position || 'Неизвестное положение', result || 'Неизвестное событие', action, p[3]].filter(Boolean).join(' · ');
}

return view.extend({
	load: function() {
		return L.resolveDefault(fs.read('/tmp/switchcontrol-state'), null);
	},
	render: function(data) {
		var m = new form.Map('switchcontrol', 'Тумблер Cudy TR3000',
			'Назначьте действие физическому двухпозиционному переключателю. Настройки применяются при следующем переключении.');
		var s = m.section(form.NamedSection, 'main', 'switchcontrol', 'Назначение');
		s.addremove = false;
		var enabled = s.option(form.Flag, 'enabled', 'Включить привязку');
		enabled.default = '0';
		enabled.rmempty = false;
		var action = s.option(form.ListValue, 'action', 'Действие');
		action.value('none', 'Ничего');
		action.value('forkop', 'Forkop — запуск, остановка и автозапуск');
		action.value('wifi', 'Wi-Fi — включение / выключение');
		action.default = 'none';
		action.rmempty = false;
		action.description = 'Остановка Forkop также отключает его Tailscale. Выключение Wi-Fi разорвёт беспроводные соединения. Положение Forkop управляет и службой, и автозапуском. При загрузке состояние считывается с тумблера. Постоянные параметры Wi-Fi не меняются.';
		var invert = s.option(form.Flag, 'invert', 'Инвертировать положения');
		invert.default = '0';
		invert.rmempty = false;
		invert.description = 'По умолчанию pressed — включить, released — выключить. При инверсии наоборот.';
		invert.depends('action', 'forkop');
		invert.depends('action', 'wifi');
		var status = E('div', { 'class': 'alert-message' }, statusText(data));
		poll.add(function() {
			return L.resolveDefault(fs.read('/tmp/switchcontrol-state'), null).then(function(value) {
				status.textContent = statusText(value);
			});
		}, 3);
		return m.render().then(function(node) {
			return E('div', {}, [node, E('h3', {}, 'Последнее событие'), status,
				E('p', {}, 'В режиме Forkop положение применяется и при загрузке роутера. Сохранение формы не меняет состояние немедленно: действие сработает при следующем переключении или загрузке. Wi-Fi управляется только при переключении.')]);
		});
	}
});
