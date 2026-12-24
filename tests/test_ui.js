'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync('root/www/luci-static/resources/view/switchcontrol/settings.js', 'utf8');
const menu = JSON.parse(fs.readFileSync('root/usr/share/luci/menu.d/luci-app-switchcontrol.json'));
const acl = JSON.parse(fs.readFileSync('root/usr/share/rpcd/acl.d/luci-app-switchcontrol.json'));
let calls = [], refreshed, options = {};
class Map {
	constructor(name) { assert.equal(name,'switchcontrol'); }
	section(cls, name, type) {
		assert.deepEqual([name,type],['main','switchcontrol']);
		return {option: (kind,key,label) => {
			let o={kind,key,label,choices:[],value(k,v){this.choices.push(k)},depends(){}};
			options[key]=o; return o;
		}};
	}
	render(){return Promise.resolve({kind:'map'});}
}
const context={
	view:{extend:x=>x},form:{Map, NamedSection:'named',Flag:'flag',ListValue:'list'},
	fs:{read:path=>{calls.push(path);return Promise.resolve('pressed\nstart\nforkop\n2026-12-25 01:00:00')}},
	L:{resolveDefault:(p,d)=>p.catch(()=>d)},poll:{add:fn=>{refreshed=fn;}},
	E:(tag,attrs,children)=>({tag,attrs,children,textContent:typeof children==='string'?children:''})
};
const app=vm.runInNewContext('(function(){'+source+'})()',context);
(async()=>{
	const tree=await app.render(await app.load());
	assert.equal(menu['admin/system/switchcontrol'].action.path,'switchcontrol/settings');
	assert.deepEqual(acl['luci-app-switchcontrol'].write.uci,['switchcontrol']);
	assert.ok(acl['luci-app-switchcontrol'].read.file['/tmp/switchcontrol-state']);
	assert.equal(options.enabled.default,'0');
	assert.deepEqual(options.action.choices,['none','forkop','wifi']);
	assert.equal(options.invert.default,'0');
	assert.match(tree.children[2].textContent,/Положение 1.*включения выполнена.*Forkop/);
	await refreshed();
	assert.equal(calls.length,2);
	assert.ok(calls.every(path=>path==='/tmp/switchcontrol-state'));
	console.log('LuCI render/status/ACL smoke test OK');
})().catch(err=>{console.error(err);process.exit(1)});
