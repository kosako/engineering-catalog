import assert from "node:assert/strict";
import { test } from "node:test";
import { add } from "../src/sample.ts";

test("2 つの数を足す", () => assert.equal(add(1, 2), 3));
