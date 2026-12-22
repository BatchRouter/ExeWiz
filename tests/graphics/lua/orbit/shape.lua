local graphics = love.graphics

-- Keep six distinct normals along each edge until the surface becomes spherical.
local function cube(n)
    local vertices, indices = {}, {}
    for axis = 1, 3 do
        for sign = -1, 1, 2 do
            local normal = {0, 0, 0}
            normal[axis] = sign
            for row = 0, n do
                for col = 0, n do
                    local point = {2 * col / n - 1, 2 * row / n - 1}
                    table.insert(point, axis, sign)
                    vertices[#vertices + 1] = {point[1], point[2], point[3], unpack(normal)}
                    if col > 0 and row > 0 then
                        local last = #vertices
                        local above = last - n - 1
                        for _, index in ipairs({above - 1, above, last, last, last - 1, above - 1}) do
                            indices[#indices + 1] = index
                        end
                    end
                end
            end
        end
    end
    local format = {{"VertexPosition", "float", 3}, {"FaceNormal", "float", 3}}
    local mesh = graphics.newMesh(format, vertices, "triangles", "static")
    mesh:setVertexMap(indices)
    return mesh
end

return function()
    local mesh = cube(30)
    local shader = graphics.newShader("assets/orbit.glsl")
    return function(x, y, scale, angle, morph)
        shader:send("angle", angle)
        shader:send("morph", morph)
        graphics.setDepthMode("less", true)
        graphics.setShader(shader)
        graphics.draw(mesh, x, y, 0, scale, scale)
        graphics.setShader()
        graphics.setDepthMode()
    end
end
