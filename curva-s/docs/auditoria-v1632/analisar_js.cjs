/* Source-only audit helper. No application module is evaluated or imported.
 * Uses Acorn embedded in Node, via --expose-internals; this is an audit-time
 * requirement, never a dependency of the PCM runtime. */
'use strict';
const fs = require('node:fs');
let acorn;
try { acorn = require('internal/deps/acorn/acorn/dist/acorn'); }
catch (error) {
  process.stderr.write('Run with node --expose-internals. Embedded Acorn unavailable: '+error.message+'\n');
  process.exit(2);
}
const request=JSON.parse(fs.readFileSync(0,'utf8'));
const result={node:process.version,parser:'Acorn '+acorn.version,files:[]};
for (const entry of request.files) {
  const text=fs.readFileSync(entry.absolute,'utf8');
  const record={path:entry.path,imports:[],api_calls:[],dynamic_expressions:[],functions:0,regex_only_candidates:[]};
  let tree;
  try { tree=acorn.parse(text,{ecmaVersion:'latest',sourceType:'module',locations:true,allowHashBang:true}); }
  catch (error) { record.parse_error=error.message;result.files.push(record);continue; }
  const importStarts=new Set();
  const literal=node=>node?.type==='Literal'&&typeof node.value==='string'?node.value:
    node?.type==='TemplateLiteral'&&node.expressions.length===0?node.quasis[0].value.cooked:null;
  const add=(node,source,kind)=> {
    const value=literal(source);
    importStarts.add(node.start);
    if(value!==null)record.imports.push({specifier:value,kind,line:node.loc.start.line,start:node.start});
    else record.dynamic_expressions.push({kind,line:node.loc.start.line,expression:text.slice(source.start,source.end).slice(0,300)});
  };
  const walk=node=> {
    if(!node||typeof node!=='object')return;
    if(['FunctionDeclaration','FunctionExpression','ArrowFunctionExpression'].includes(node.type))record.functions++;
    if(node.type==='ImportDeclaration')add(node,node.source,'static_import');
    if((node.type==='ExportNamedDeclaration'||node.type==='ExportAllDeclaration')&&node.source)add(node,node.source,'reexport');
    if(node.type==='ImportExpression')add(node,node.source,'dynamic_import');
    if(node.type==='CallExpression') {
      const c=node.callee;
      const name=c.type==='Identifier'?c.name:c.type==='MemberExpression'&&!c.computed&&c.property?.name==='api'?'member.api':null;
      if(['api','member.api','fetch'].includes(name)&&node.arguments.length) {
        const value=literal(node.arguments[0]);
        if(name!=='fetch'||value?.startsWith('/api/'))record.api_calls.push({callee:name,line:node.loc.start.line,literal:value,expression:value===null?text.slice(node.arguments[0].start,node.arguments[0].end).slice(0,200):undefined});
      }
    }
    for(const [key,value] of Object.entries(node)) {
      if(['loc','start','end'].includes(key))continue;
      if(Array.isArray(value))for(const child of value)walk(child);
      else if(value&&typeof value==='object')walk(value);
    }
  };
  walk(tree);
  // Demonstrates why searching text alone overstates actual import edges:
  // fixtures, comments and regular expressions remain data in the AST.
  const pattern=/\bimport\s*\(\s*(['"])([^'"\r\n]+)\1/g;
  for(const match of text.matchAll(pattern)) {
    if(!importStarts.has(match.index))record.regex_only_candidates.push({line:text.slice(0,match.index).split('\n').length,specifier:match[2],classification:'text_match_not_import_expression'});
  }
  result.files.push(record);
}
process.stdout.write(JSON.stringify(result));
